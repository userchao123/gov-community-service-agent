"""Quick test runner for 8 gov service test cases."""
import json, urllib.request, time, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

CASES = [
    ("policy-1", "苏州公积金怎么提取出来？需要什么条件？"),
    ("policy-2", "我的社保卡前两天丢了，怎么补办？要带什么东西？"),
    ("record-1", "帮我查一下我最近的办件申请记录"),
    ("record-2", "查一下我最近的预约记录"),
    ("appointment", "我想预约明天上午去政务中心办护照，帮我约一个号。"),
    ("guide", "办理房产证需要准备哪些材料？"),
    ("complaint", "我要投诉工业园区政务中心3楼3号窗口那个工作人员，态度太差了"),
    ("edge", "你好"),
]

for label, question in CASES:
    print(f"\n{'='*60}")
    print(f"CASE: [{label}] {question[:60]}")
    print(f"{'='*60}")

    data = json.dumps({
        "query": question,
        "user_id": "user_1001",
        "session_id": f"test_{label}"
    }).encode()

    req = urllib.request.Request(
        "http://127.0.0.1:5001/api/chat",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            answer = ""
            for line in body.split("\n"):
                if line.startswith("data: ") and line[6:].strip() not in ("[DONE]", ""):
                    try:
                        obj = json.loads(line[6:])
                        if "content" in obj:
                            answer += obj["content"]
                    except Exception:
                        pass
            elapsed = time.time() - t0
            print(f"LATENCY: {elapsed:.1f}s | CHARS: {len(answer)}")
            print(answer[:500])
            if len(answer) > 500:
                print(f"... (truncated, {len(answer)} total)")
    except Exception as e:
        elapsed = time.time() - t0
        print(f"ERROR ({elapsed:.1f}s): {e}")

print("\n\nALL DONE")
