"""
OpenMDR Python → Node bridge
=============================
Bridge obsolete. OpenMDR Node.js server replaced by Python Registry on port 8080.
This file is kept for backwards compatibility in the upload pipeline but does nothing.
"""

def push_one(report_id, *args, **kwargs):
    print(f"[bridge] Skipping Node push for {report_id}. Using Python Registry on port 8080.")
    return True

def push_all(*args, **kwargs):
    print("[bridge] Skipping Node push. Using Python Registry on port 8080.")
    return 0, 0

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        push_one(sys.argv[1])
    else:
        push_all()
