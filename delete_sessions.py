import shutil
import os

path = r"D:\V1 项目\auto_design_v1.1\data\sessions"
for d in os.listdir(path):
    full_path = os.path.join(path, d)
    if os.path.isdir(full_path):
        shutil.rmtree(full_path)
        print(f"Deleted: {d}")

print("Done.")
