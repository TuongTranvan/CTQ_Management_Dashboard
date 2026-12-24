import json
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


class FPYAVIEmailService:
    # =====================================================
    # ĐIỀU KIỆN LỌC CẢNH BÁO (CHỈ SIPLET & FOLDER LOTREC)
    # =====================================================
    YIELD_ALERT_THRESHOLD = 85.0  # Cảnh báo khi Yield < 85%
    SIPLET_MACHINES = {"AVI-S01", "AVI-S02", "AVI-S03", "AVI-S04", "AVI-S05"}
    TARGET_FOLDER_TYPE = "LotRec"

    # =====================================================
    # CẤU HÌNH SMTP SERVER NỘI BỘ
    # =====================================================
    SMTP_HOST = "https://outlook.cloud.microsoft/mail/"    # <-- ĐIỀN IP / DOMAIN SMTP RELAY SERVER NỘI BỘ
    SMTP_PORT = 587                 # 25 (SMTP Relay nội bộ) hoặc 587 (TLS)
    SMTP_USER = "tuong.tranvan@amkor.com"                # Để trống nếu SMTP Relay nội bộ không yêu cầu auth
    SMTP_PASSWORD = "Toilaainew2026@"            # Để trống nếu SMTP Relay nội bộ không yêu cầu auth
    USE_TLS = False                 # Đổi thành True nếu dùng cổng 587

    SENDER_EMAIL = "tuong.tranvan@amkor.com"
    RECEIVER_EMAILS = [
        "duc.trinhle@amkor.com",
    ]

    # =====================================================
    # HÀM ĐÁNH GIÁ & GỬI EMAIL CẢNH BÁO
    # =====================================================

    @classmethod
    def check_and_send_low_yield_alerts(cls, synced_lots: list[dict]) -> dict:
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
        subject = (
            f"[CẢNH BÁO AVI SIPLET] {len(low_yield_lots)} Lot mới (LotRec) có Yield dưới "
            f"{cls.YIELD_ALERT_THRESHOLD:.0f}%"
        )

        rows_html = ""
        for item in low_yield_lots:
            total_units = int(item.get("total_units") or 0)
            reject_units = int(item.get("total_reject_units") or 0)
            rows_html += f"""
            <tr>
              <td style="padding:8px;border:1px solid #cbd5e1;"><b>{item.get('lot_number', '—')}</b></td>
              <td style="padding:8px;border:1px solid #cbd5e1;">{item.get('machine_id', '—')}</td>
              <td style="padding:8px;border:1px solid #cbd5e1;">{item.get('jobspec') or '—'}</td>
              <td style="padding:8px;border:1px solid #cbd5e1;color:#dc2626;font-weight:bold;">
                {item['machine_yield']:.2f}%
              </td>
              <td style="padding:8px;border:1px solid #cbd5e1;">
                {reject_units:,} / {total_units:,}
              </td>
              <td style="padding:8px;border:1px solid #cbd5e1;font-size:12px;">
                {item.get('top_defects', '—')}
              </td>
            </tr>
            """

        html_body = f"""
        <html>
          <body style="font-family: Arial, sans-serif; font-size: 13px; color: #1e293b;">
            <h3 style="color: #dc2626; margin-bottom: 8px;">
              Cảnh báo tự động AVI Siplet: Tỷ lệ Yield (LotRec) dưới {cls.YIELD_ALERT_THRESHOLD:.0f}%
            </h3>
            <p style="margin-top: 0;">
              Hệ thống giám sát 24/7 vừa phát hiện các Lot mới thuộc dòng <b>Siplet</b> (thư mục <b>LotRec</b>) có tỷ lệ đạt thấp hơn ngưỡng quy định:
            </p>
            <table style="border-collapse: collapse; width: 100%; max-width: 880px;">
              <thead>
                <tr style="background-color: #f1f5f9;">
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">Mã Lot</th>
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">Máy Siplet</th>
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">Device</th>
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">Yield</th>
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">NG / Tổng</th>
                  <th style="padding:8px;border:1px solid #cbd5e1;text-align:left;">Top 3 lỗi nổi bật</th>
                </tr>
              </thead>
              <tbody>{rows_html}</tbody>
            </table>
          </body>
        </html>
        """

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = cls.SENDER_EMAIL
        msg["To"] = ", ".join(cls.RECEIVER_EMAILS)
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        try:
            with smtplib.SMTP(cls.SMTP_HOST, cls.SMTP_PORT, timeout=10) as server:
                if cls.USE_TLS:
                    server.starttls()
                if cls.SMTP_USER and cls.SMTP_PASSWORD:
                    server.login(cls.SMTP_USER, cls.SMTP_PASSWORD)
                server.sendmail(cls.SENDER_EMAIL, cls.RECEIVER_EMAILS, msg.as_string())

            print(f"[FPYAVIEmailService] Đã gửi mail cảnh báo Siplet (LotRec) cho {len(low_yield_lots)} Lot.")
            return {"sent": True, "count": len(low_yield_lots), "receivers": cls.RECEIVER_EMAILS}
        except Exception as exc:
            print(f"[FPYAVIEmailService] Lỗi gửi email cảnh báo: {exc}")
            return {"sent": False, "error": str(exc)}
