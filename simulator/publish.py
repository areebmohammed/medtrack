import argparse, time, random, requests
from datetime import datetime, timezone

def main():
  p = argparse.ArgumentParser()
  p.add_argument('--patient-id', default='p1')
  p.add_argument('--device-id', default='d1')
  p.add_argument('--rate', type=float, default=1.0, help='readings per second')
  p.add_argument('--url', default='http://localhost:8000/ingest')
  args = p.parse_args()

  period = 1.0 / args.rate if args.rate > 0 else 1.0
  hr = 75; spo2 = 97; steps = 0
  while True:
    hr = max(30, min(180, int(hr + random.randint(-3, 3))))
    spo2 = max(85, min(100, int(spo2 + random.randint(-1, 1))))
    steps += random.randint(0, 3)
    payload = {
      "ts": datetime.now(timezone.utc).isoformat(),
      "patient_id": args.patient_id,
      "device_id": args.device_id,
      "hr": hr, "spo2": spo2, "steps": steps, "motion": random.random()*2.0
    }
    try: requests.post(args.url, json=payload, timeout=5)
    except Exception as e: print("post failed:", e)
    time.sleep(period)

if __name__ == "__main__": main()
