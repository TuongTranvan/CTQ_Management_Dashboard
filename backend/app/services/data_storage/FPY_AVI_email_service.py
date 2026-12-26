import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path


def _is_email_alert_enabled() -> bool:
    """
    Đọc biến ENABLE_AVI_EMAIL_ALERT từ biến môi trường hoặc tệp .env (không cần cài python-dotenv).
    Mặc định trả về False (tắt trên máy Local), chỉ bật khi có ENABLE_AVI_EMAIL_ALERT=true trên Server.
    """
    env_val = os.getenv("ENABLE_AVI_EMAIL_ALERT")
    if env_val is not None:
        return env_val.strip().lower() == "true"

    # Tìm tệp .env ở thư mục hiện tại (backend/) hoặc thư mục cha
    for env_path in (Path(".env"), Path(__file__).resolve().parents[3] / ".env"):
        if env_path.is_file():
            try:
                for line in env_path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, val = line.split("=", 1)
                    if key.strip() == "ENABLE_AVI_EMAIL_ALERT":
                        return val.strip().strip('"').strip("'").lower() == "true"
            except Exception:
                pass
    return False


class FPYAVIEmailService:
    # =====================================================
    # CỜ BẬT / TẮT GỬI MAIL TỪ FILE .ENV
    # =====================================================
    ENABLE_EMAIL_ALERT = _is_email_alert_enabled()

    # =====================================================
    # ĐIỀU KIỆN LỌC CẢNH BÁO (CHỈ SIPLET & FOLDER LOTREC)
    # =====================================================
    YIELD_ALERT_THRESHOLD = 85.0  # Cảnh báo khi Yield < 85%
    SIPLET_MACHINES = {"AVI-S01", "AVI-S02", "AVI-S03", "AVI-S04", "AVI-S05"}
    TARGET_FOLDER_TYPE = "LotRec"

    # =====================================================
    # CẤU HÌNH POWER AUTOMATE WEBHOOK URL
    # =====================================================
    POWER_AUTOMATE_WEBHOOK_URL = "https://default423f5ac8ab264dfa9ebf59d3def9fb.d0.environment.api.powerplatform.com:443/powerautomate/automations/direct/cu/04/workflows/b5cb0280c39243ab85cd6129c2b2567a/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=0bbJ2ryqPKtfppza0Y6DXbfHHh-W6zFmHCyxWyfy6jo"

    RECEIVER_EMAILS = [
        "Duc.Trinhle@amkor.com",
    ]
    CC_EMAILS = [
        "tuong.tranvan@amkor.com",
        "duong.nguyendang@amkor.com",
    ]

    # =====================================================
    # HÀM ĐÁNH GIÁ & GỬI EMAIL CẢNH BÁO
    # =====================================================

    @classmethod
    def check_and_send_low_yield_alerts(cls, synced_lots: list[dict]) -> dict:
        if not cls.ENABLE_EMAIL_ALERT:
            print("[FPYAVIEmailService] Bỏ qua gửi mail (ENABLE_AVI_EMAIL_ALERT=false).")
            return {"sent": False, "reason": "disabled_in_env"}

        if not synced_lots:
            return {"sent": False, "reason": "no_synced_lots"}

        low_yield_items = []
        for lot in synced_lots:
            machine_id = str(lot.get("machine_id") or "").strip().upper()
            folder_type = str(lot.get("folder_type") or "").strip()

            if machine_id not in cls.SIPLET_MACHINES:
                continue

            if folder_type != cls.TARGET_FOLDER_TYPE:
                continue

            lot_yield = float(lot.get("machine_yield") or 0)
            if lot_yield < cls.YIELD_ALERT_THRESHOLD:
                low_yield_items.append({
                    **lot,
                    "machine_id": machine_id,
                    "machine_yield": lot_yield,
                    "top_defects": cls._extract_top_defects(
                        lot.get("reject_breakdown_json")
                    ),
                })

        if not low_yield_items:
            return {"sent": False, "reason": "no_lot_below_threshold"}

        return cls.send_alert_email(low_yield_items)

    @staticmethod
    def _extract_top_defects(reject_breakdown_json: str | None, top_n: int = 3) -> str:
        if not reject_breakdown_json:
            return "—"
        try:
            breakdown = json.loads(reject_breakdown_json)
            flat_defects = []
            for category, defects in breakdown.items():
                if isinstance(defects, dict):
                    for defect_name, count in defects.items():
                        flat_defects.append((f"{category}: {defect_name}", int(count or 0)))

            flat_defects.sort(key=lambda x: x[1], reverse=True)
            if not flat_defects:
                return "—"
            return ", ".join([f"{name} ({cnt})" for name, cnt in flat_defects[:top_n]])
        except Exception:
            return "—"

    @classmethod
    def send_alert_email(cls, low_yield_lots: list[dict]) -> dict:
        if not cls.ENABLE_EMAIL_ALERT:
            return {"sent": False, "reason": "disabled_in_env"}

        if not cls.POWER_AUTOMATE_WEBHOOK_URL or not cls.POWER_AUTOMATE_WEBHOOK_URL.startswith("https://"):
            return {"sent": False, "error": "Chưa cấu hình POWER_AUTOMATE_WEBHOOK_URL hợp lệ"}

        subject = (
            f"[CẢNH BÁO AVI SIPLET] {len(low_yield_lots)} Lot mới (LotRec) có Yield dưới "
            f"{cls.YIELD_ALERT_THRESHOLD:.0f}%"
        )

        # Lấy thời gian hiện tại làm mặc định nếu lot không có trường thời gian riêng
        current_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        rows_html = ""
        for item in low_yield_lots:
            # Ưu tiên lấy trường thời gian trong dict lot (nếu có), không thì dùng giờ hiện tại
            lot_time = (
                item.get("end_datetime")
                or item.get("start_datetime")
                or item.get("scan_time")
                or item.get("created_at")
                or item.get("time")
                or current_time_str
            )

            rows_html += f"""
            <tr>
              <td style="padding:8px;border:1px solid #cbd5e1;"><b>{item.get('lot_number', '—')}</b></td>
              <td style="padding:8px;border:1px solid #cbd5e1;">{item.get('machine_id', '—')}</td>
              <td style="padding:8px;border:1px solid #cbd5e1;">{item.get('jobspec') or '—'}</td>
              <td style="padding:8px;border:1px solid #cbd5e1;color:#dc2626;font-weight:bold;">
                {item['machine_yield']:.2f}%
              </td>
              <td style="padding:8px;border:1px solid #cbd5e1;">{lot_time}</td>
            </tr>
            """

        html_body = f"""
        <html>
          <body style="font-family: Arial, sans-serif; font-size: 13px; color: #1e293b;">
            <h3 style="color: #dc2626; margin-bottom: 8px;">
                Warning Yield Rate [&lt; {cls.YIELD_ALERT_THRESHOLD:.0f}%]
            </h3>
            <table style="border-collapse: collapse; width: 100%; max-width: 880px;">
              <thead>
                <tr style="background-color: #f1f5f9;">
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">Lot</th>
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">Machine</th>
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">Device</th>
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">Yield</th>
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">Time</th>
                </tr>
              </thead>
              <tbody>{rows_html}</tbody>
            </table>
          </body>
        </html>
        """

        payload = json.dumps({
            "type": "message",
            "attachments": [],
            "to": "; ".join(cls.RECEIVER_EMAILS),
            "cc": "; ".join(cls.CC_EMAILS),
            "subject": subject,
            "html_body": html_body,
        }).encode("utf-8")


        req = urllib.request.Request(
            cls.POWER_AUTOMATE_WEBHOOK_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                status_code = resp.getcode()
            print(f"[FPYAVIEmailService] Đã gửi mail qua Power Automate (HTTP {status_code}).")
            return {"sent": True, "status_code": status_code, "count": len(low_yield_lots)}
        except urllib.error.HTTPError as http_err:
            err_body = http_err.read().decode("utf-8", errors="ignore")
            print(f"[FPYAVIEmailService] HTTP Error {http_err.code}: {err_body}")
            return {"sent": False, "error": f"HTTP {http_err.code}: {err_body}"}
        except Exception as exc:
            print(f"[FPYAVIEmailService] Lỗi gọi Power Automate Webhook: {exc}")
            return {"sent": False, "error": str(exc)}
