# -*- coding: utf-8 -*-
import sys
import argparse

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--text", help="Text content")
    args = parser.parse_args()
    
    print("PowerShell encoding test")
    if args.text:
        print("Received text:", repr(args.text))
        print("UTF-8 bytes:", args.text.encode('utf-8', errors='backslashreplace'))
        
        # Try to fix
        try:
            fixed = args.text.encode('latin1').decode('gb2312')
            print("Fixed:", repr(fixed))
        except Exception as e:
            print("Cannot fix:", str(e))
    else:
        print("未提供 --text 参数")
