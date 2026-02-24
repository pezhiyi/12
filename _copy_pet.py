# -*- coding: utf-8 -*-
import shutil
from pathlib import Path
src = Path(r"C:\Users\15510\.cursor\projects\d-V1\assets\c__Users_15510_AppData_Roaming_Cursor_User_workspaceStorage_2650527b72a3a50f52df0faea6b46e0c_images_wok-a99c25ae-43fb-4245-820e-4dc9fa8e4f2d.png")
dst = Path(__file__).parent / "data" / "sessions" / "041" / "input" / "pet.png"
dst.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(src, dst)
print("OK" if dst.exists() and dst.stat().st_size > 100 else "FAIL")
