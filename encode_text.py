import base64
text = "小猫崽"
b64 = base64.b64encode(text.encode('utf-8')).decode()
print(f"Base64: {b64}")
