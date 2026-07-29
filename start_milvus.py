"""Start Milvus embedded server on port 19530 and keep running."""
from milvus import default_server
import time
import sys

if __name__ == "__main__":
    default_server.set_base_dir("./milvus_data")
    default_server.listen_port = 19530
    default_server.start()
    server_address = default_server.server_address
    print(f"[OK] Milvus embedded server started at {server_address}", flush=True)
    print(f"   Listen port: {default_server.listen_port}", flush=True)
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("[STOP] Stopping Milvus...")
        default_server.stop()
        sys.exit(0)
