import curl_cffi
import json
import gzip
import hashlib
import os
import time
import random
import base64
import numpy as np
import threading
from io import BytesIO
from PIL import Image
from urllib.parse import urlparse
from lib.logging import printf, Levels, C, Fore
from lib.fp import get_fingerprint



class CaptchaFoxSolver:
    icon = 50
    slider_width = 300
    slider_knob = 32

    def __init__(self, sub_domain: str, site_url: str, site_key: str, gpu: str, proxy: str = None, is_challenge: bool = False):
        self.sub_domain = sub_domain
        self.site_url = site_url
        self.site_key = site_key
        self.gpu = gpu
        self.is_challenge = is_challenge
        self.session = curl_cffi.Session(impersonate="chrome146")
        self.session.headers = {
            'accept': '*/*',
            'accept-language': 'en-US,en;q=0.9;',
            'cache-control': 'no-cache',
            'origin': site_url,
            'pragma': 'no-cache',
            'priority': 'u=1, i',
            'referer': site_url + "/",
            'sec-ch-ua': '"Google Chrome";v="147", "Not.A/Brand";v="8", "Chromium";v="147"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'sec-fetch-dest': 'empty',
            'sec-fetch-mode': 'cors',
            'sec-fetch-site': 'same-site',
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36',
            'x-pulse': '001609da940c2d61',
        }
        if proxy:
            self.session.proxies = {
                "https": proxy,
                "http": proxy
            }
        # printf(
        #     Levels.DEBUG,
        #     args={
        #         "gpu": self.gpu
        #     }
        # )
    
    @classmethod
    def find_gap(cls, data):
        if isinstance(data, bytes):
            img = Image.open(BytesIO(data))
        else:
            img = Image.open(data)
        px = np.array(img.convert("RGBA"), copy=False)
        res = cls.find_x(px)
        if res is None:
            raise Exception("no pixel")
        return res
    
    @classmethod
    def find_x(cls, px):
        rows = np.asarray([10, 25, 60, 95, 105], dtype=np.int64)
        rows = rows[rows < px.shape[0]]
        if rows.size == 0:
            return None

        subset = px[rows, :, :]
        mask_rgb = (subset[:, :, :3] != 0).all(axis=2)
        mask_a = subset[:, :, 3] == 255
        mask = mask_rgb & mask_a

        has_hit = mask.any(axis=1)
        if not has_hit.any():
            return None

        first_hits = mask.argmax(axis=1)[has_hit]
        used_rows = rows[has_hit]

        return {
            "x": int(first_hits.mean()) + 23,
            "y": int(used_rows.mean())
        }
    
    @classmethod
    def calc_pos(cls, challenge: dict) -> int:
        bg = challenge["challenge"]["bg"]
        img_b64 = bg[bg.index(",") + 1 :]
        img = base64.b64decode(img_b64)
        gap_data = cls.find_gap(img)
        px = int(gap_data["x"] / 2) - (cls.icon // 2) + random.randint(-5, 5)
        px = max(0, min(px, cls.slider_width - cls.slider_knob))
        # printf(
        #     Levels.INFO,
        #     args={
        #         "px": px
        #     }
        # )
        return px
    
    @staticmethod
    def pack(payload: dict) -> bytes:
        raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        comp = bytearray(gzip.compress(raw, compresslevel=6, mtime=0))
        comp[9] = 3
        out = bytearray(2 + len(comp))
        out[0] = 1
        out[1] = 4
        for i in range(len(comp)):
            out[2 + i] = comp[i] ^ ((i + 4) & 0xFF)
        return bytes(out)
    
    @classmethod
    def pow(cls, array):
        st = time.time()
        base = hashlib.sha256(array[1].encode())
        difficulty = int(array[2], 2)
        prefix = "0" * difficulty
        counter = 0
        while True:
            hasher = base.copy()
            hasher.update(str(counter).encode())
            if hasher.hexdigest().startswith(prefix):
                break
            counter += 1
        printf(
            Levels.INFO,
            args={
                "counter": counter,
                "difficulty": difficulty,
                "pow_elapsed": f"{(time.time() - st) * 1000:.0f}ms"
            }
        )
        return counter
    
    @classmethod
    def gen_moves(cls, target: int):
        goal = max(0, min(int(target), cls.slider_width - cls.slider_knob))
        steps = random.randint(18, 30)
        xs = []
        current_x = 0
        for i in range(steps):
            remaining = goal - current_x
            if remaining <= 0:
                break
            base_step = max(1, remaining // max(1, (steps - i)))
            step = min(remaining, base_step + random.randint(0, 3))
            current_x += step
            xs.append(current_x)
            if current_x >= goal:
                break
        if not xs or xs[-1] != goal:
            xs.append(goal)
        xs = xs[:40]

        y = 0
        moves = []
        y_bias = random.choice([-2, -1, 0, 1])
        for x in xs:
            y += random.randint(-1, 1)
            if random.random() < 0.5:
                y += y_bias
            y = max(-15, min(15, y))
            moves.extend([y, x])
        duration = round(max(0.5, random.uniform(0.6, 1.4) + len(xs) * 0.01), 2)
        if not moves:
            moves = [0, goal]
        return moves[:80], duration
    
    def solve(self):
        self.solve_time = time.time()
        self.host = urlparse(self.site_url).netloc
        self.config = self.session.get(f"{self.sub_domain}/captcha/{self.site_key}/config?site={self.site_url}").json()
        #print(self.config)
        payload = {
            "lng": "en",
            "h": self.config["h"],
            "cs": get_fingerprint(self.gpu, self.site_url),
            "host": self.host,
            "k": 0,
            "type": "slide"
        }
        if self.config.get("m") and self.is_challenge is False:
            payload["k"] = self.pow(self.config["m"]) 
        challenge_response = self.session.post(
            f"{self.sub_domain}/captcha/{self.site_key}/challenge",
            data=self.pack(payload),
            headers={
                "content-type": "text/plain"
            }
        ).json()
        #print(challenge_response)
        if challenge_response.get("solved", False) == True:
            printf(
                Levels.SOLVED,
                args={
                    "token": challenge_response["token"],
                    "variant": "silent-pass",
                    "site_url": self.site_url,
                    "solve_time": f"{(time.time() - self.solve_time) * 1000:.0f}ms"
                }
            )
            return {
                **challenge_response,
                "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36"
            }
        else:
            if self.is_challenge is False:
                return {
                    "error": "ERROR_CHALLENGE_REQUIRED",
                    "solved": False
                }
            else:
                pos = self.calc_pos(challenge_response)
                moves, t = self.gen_moves(pos)
                verify_payload = {
                    "sk": self.site_key,
                    "mv": moves,
                    "t": t,
                    "p": pos,
                    "h": challenge_response["h"],
                    "cs": get_fingerprint(self.gpu, self.site_url),
                    "k": self.pow(challenge_response["j"]) ,
                    "type": challenge_response["type"],
                    "host": self.host
                }
                verify_response = self.session.post(
                    f"{self.sub_domain}/captcha/verify",
                    data=self.pack(verify_payload),
                    headers={
                        'Accept': '*/*',
                        'Accept-Language': 'en-US;q=0.9,en;q=0.8',
                        'Connection': 'keep-alive',
                        'Content-Type': 'text/plain',
                        'Host': urlparse(self.sub_domain).netloc,
                        'Origin': self.site_url,
                        'Referer': self.site_url + "/",
                        'Sec-Fetch-Dest': 'empty',
                        'Sec-Fetch-Mode': 'cors',
                        'Sec-Fetch-Site': 'cross-site',
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36',
                        'X-Pulse': '2bd77e6f8a17bc0e',
                        'sec-ch-ua': '"Chromium";v="147", "Google Chrome";v="147", "Not/A)Brand";v="8"',
                        'sec-ch-ua-mobile': '?0',
                        'sec-ch-ua-platform': '"Windows"',
                    }
                ).json()
                #print(verify_response)
                if verify_response.get("solved", False) == True:
                    printf(
                        Levels.SOLVED,
                        args={
                            "token": verify_response["token"],
                            "variant": "challenge-pass",
                            "site_url": self.site_url,
                            "solve_time": f"{(time.time() - self.solve_time) * 1000:.0f}ms"
                        }
                    )
                    return {
                        **verify_response,
                        "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36"
                    }
                else:
                    return verify_response




if __name__ == "__main__":
    CaptchaFoxSolver(
        "https://api.captchafox.com", 
        "https://captchafox.com/", 
        "sk_bo3q016TDv4Jey6fibTVChVS9z-cYdCO", 
        random.choice(
            open("./assets/gpus.txt", "r").readlines()
        ).strip()
    ).solve()
