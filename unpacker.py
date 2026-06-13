import gzip, json



def unpack(data_bytes: bytes) -> dict:
    comp = bytearray(len(data_bytes) - 2)

    for i in range(len(comp)):
        comp[i] = data_bytes[i + 2] ^ ((i + 4) & 0xFF)

    raw = gzip.decompress(bytes(comp))
    return json.dumps(json.loads(raw.decode("utf-8")), indent=4, ensure_ascii=False)

unpacked = unpack(bytes.fromhex("".join(open("e.txt", "r").read().split())))
print(unpacked)
open("unpacked.json", "w").write(unpacked)