import cv2
import numpy as np
import qrcode
import tempfile

from app.services.qr_service import detect_qr_from_image

# Generate a QR code image
qr = qrcode.QRCode(version=1, box_size=10, border=4)
qr.add_data("https://www.example.com/verify")
qr.make(fit=True)
img = qr.make_image(fill_color="black", back_color="white")
img = img.convert("RGB")
img_cv = np.array(img)
img_cv = img_cv[:, :, ::-1].copy() # RGB to BGR

# Test QR detection
res = detect_qr_from_image(img_cv)
print("QR Result:", res)
