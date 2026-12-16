#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mini Compressor Simulator  (과제 제공 파일 - 수정하지 마세요 / Do not modify)

컴프레셔 3대의 데이터를 5초마다 만들어서 보냅니다.  (Python 3.8+, 추가 설치 없음)

사용 예 (Usage)
  python gateway_simulator.py                                   # 화면에 출력만 (데이터 모양 확인)
  python gateway_simulator.py --url http://localhost/collect.php  # 내 웹 주소로 HTTP POST
  python gateway_simulator.py --url http://localhost:8080/collect --slaves 4

보내는 데이터 (HTTP POST, Content-Type: application/json)
  {
    "gateway_id": "GW-TEST-01",
    "slave_id": "01",
    "data": [
      {"name": "RUN_STATE", "value": 1},
      {"name": "AIR_P",     "value": 7.02},
      {"name": "DISC_T",    "value": 83.4},
      {"name": "MOTOR_POW", "value": 42150}
    ]
  }

(선택 과제용) MQTT 로 보내기:  pip install paho-mqtt  후
  python gateway_simulator.py --mqtt localhost
  -> topic: aztest/{gateway_id}/{slave_id},  payload: 위 "data" 배열
"""

import argparse
import json
import random
import sys
import time
import urllib.error
import urllib.request

PROFILES = ["stable", "overheat", "cycle"]


def log(msg):
    print(time.strftime("%H:%M:%S") + "  " + msg, file=sys.stderr, flush=True)


class Compressor:
    def __init__(self, slave_id, profile):
        self.slave_id = slave_id
        self.profile = profile
        self.air_p = 0.3
        self.disc_t = 35.0

    def scenario(self, t):
        """t(초) 시점의 상황: (운전여부, 과열여부)"""
        if self.profile == "overheat":
            return True, 240 <= t % 360 < 330   # 6분마다 약 1분 30초 과열
        if self.profile == "cycle":
            return t % 240 < 150, False         # 4분 중 1분 30초 정지
        return True, False

    def step(self, t, dt):
        running, overheat = self.scenario(t)
        target_t = (104.0 if overheat else 83.0) if running else 35.0
        target_p = 7.0 if running else 0.3
        self.disc_t += (target_t - self.disc_t) * min(1.0, dt / 20.0) + random.uniform(-0.4, 0.4)
        self.air_p += (target_p - self.air_p) * min(1.0, dt / 10.0)
        if running:
            self.air_p += random.uniform(-0.08, 0.08)
        self.air_p = max(0.0, self.air_p)

        power_w = 0
        if running:
            power_w = int(random.uniform(38000, 46000) + (3000 if overheat else 0))

        return [
            {"name": "RUN_STATE", "value": 1 if running else 0},
            {"name": "AIR_P", "value": round(self.air_p, 2)},
            {"name": "DISC_T", "value": round(self.disc_t, 1)},
            {"name": "MOTOR_POW", "value": power_w},
        ]


def make_sender(args):
    if args.mqtt:
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            sys.exit("MQTT 모드는 paho-mqtt 가 필요합니다:  pip install paho-mqtt")
        cid = "sim-%04d" % random.randint(0, 9999)
        if hasattr(mqtt, "CallbackAPIVersion"):
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)
        else:
            client = mqtt.Client(client_id=cid)
        if args.user:
            client.username_pw_set(args.user, args.password)
        try:
            client.connect(args.mqtt, args.port, keepalive=30)
        except Exception as e:
            sys.exit("MQTT 브로커 접속 실패 (%s:%d): %s" % (args.mqtt, args.port, e))
        client.loop_start()
        log("MQTT 브로커 접속: %s:%d" % (args.mqtt, args.port))

        def send(slave_id, data):
            client.publish("aztest/%s/%s" % (args.gateway, slave_id), json.dumps(data))
        return send

    if args.url:
        def send(slave_id, data):
            body = json.dumps({"gateway_id": args.gateway, "slave_id": slave_id, "data": data}).encode("utf-8")
            req = urllib.request.Request(args.url, data=body, method="POST",
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=5) as res:
                    log("[%s] POST -> %d" % (slave_id, res.status))
            except urllib.error.HTTPError as e:
                log("[%s] POST -> %d (서버 오류 응답)" % (slave_id, e.code))
            except Exception as e:
                log("[%s] POST 실패: %s" % (slave_id, e))
        return send

    def send(slave_id, data):
        print(json.dumps({"gateway_id": args.gateway, "slave_id": slave_id, "data": data}), flush=True)
    return send


def main():
    ap = argparse.ArgumentParser(description="Mini Compressor Simulator")
    ap.add_argument("--url", help="데이터를 POST 할 내 웹 주소")
    ap.add_argument("--gateway", default="GW-TEST-01", help="게이트웨이 ID")
    ap.add_argument("--slaves", type=int, default=3, help="컴프레셔 대수 (1~99)")
    ap.add_argument("--interval", type=float, default=5.0, help="전송 주기(초)")
    ap.add_argument("--speed", type=float, default=1.0, help="시나리오 시간 배속 (검토용)")
    ap.add_argument("--mqtt", help="(선택 과제) MQTT 브로커 주소")
    ap.add_argument("--port", type=int, default=1883, help="MQTT 포트")
    ap.add_argument("--user", default="", help="MQTT 아이디")
    ap.add_argument("--password", default="", help="MQTT 비밀번호")
    args = ap.parse_args()

    if not 1 <= args.slaves <= 99:
        sys.exit("--slaves 는 1~99")

    send = make_sender(args)
    comps = [Compressor("%02d" % i, PROFILES[(i - 1) % len(PROFILES)])
             for i in range(1, args.slaves + 1)]
    log("시작: gateway=%s, slaves=%d, interval=%.1fs" % (args.gateway, args.slaves, args.interval))

    start = time.time()
    try:
        while True:
            t = (time.time() - start) * args.speed
            for c in comps:
                send(c.slave_id, c.step(t, args.interval * args.speed))
            time.sleep(args.interval)
    except KeyboardInterrupt:
        log("종료")


if __name__ == "__main__":
    main()
