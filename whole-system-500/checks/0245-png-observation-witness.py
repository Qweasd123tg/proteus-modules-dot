# Synthetic PNG observations only. No calls to GUI, main, subprocess, file I/O or networking.
import json, hashlib, struct, sys, zlib
from io import BytesIO
import PIL
from PIL import Image, ImageChops, UnidentifiedImageError
def colors(stage):
    return [tuple((stage * factor + index * offset + base) % 256
                  for factor, offset, base in ((63, 97, 40), (31, 71, 70), (17, 43, 100)))
            for index in range(2)]


def pixels(path, stage):
    with Image.open(path) as frame:
        frame = frame.convert("RGB")
    # Each channel differs between the two stage colors. A channel scores 0
    # for the first, 2 for the second and 1 otherwise: only exact RGB matches
    # can sum to 0 or 6. Keep the temporary channel buffers tile-sized.
    tables = []
    for first, second in zip(*colors(stage)):
        table = bytearray([1]) * 256
        table[first], table[second] = 0, 2
        tables.append(table)
    counts = [0, 0]
    for top in range(0, frame.height, 64):
        for left in range(0, frame.width, 1024):
            tile = frame.crop((left, top, min(left + 1024, frame.width), min(top + 64, frame.height)))
            r, g, b = (channel.point(table) for channel, table in zip(tile.split(), tables))
            hist = ImageChops.add(ImageChops.add(r, g), b).histogram()
            counts[0] += hist[0]
            counts[1] += hist[6]
    return counts


def inspect_capture(path, stage, empty=False):
    # A later replacement of the path cannot bind another PNG to these counts.
    data = path.read_bytes()
    with BytesIO(data) as frame:
        counts = pixels(frame, stage)
    accepted = all(count == 0 for count in counts) if empty else min(counts) >= 50000
    if not accepted:
        return counts, None
    return counts, {"stage": stage, "empty": empty, "pixel_counts": counts,
                    "expected_colors": colors(stage), "screenshot": path.name,
                    "sha256": hashlib.sha256(data).hexdigest()}



def old_fresh(path, stage, empty=False):
    counts = pixels(path, stage)
    accepted = all(count == 0 for count in counts) if empty else min(counts) >= 50000
    if accepted:
        return {"stage": stage, "empty": empty, "pixel_counts": counts,
                "expected_colors": colors(stage), "screenshot": path.name,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

def old_saved(path, previous):
    receipt = {"captures":[]}
    counts = pixels(path, previous)
    if min(counts) < 50000:
        raise RuntimeError(f"saved initial stage {previous} was not painted")
    receipt["captures"].append({"stage": previous, "empty": False,
                                "pixel_counts": counts, "expected_colors": colors(previous),
                                "screenshot": path.name,
                                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})

    return receipt['captures'][0]

class Frame(BytesIO):
    def __init__(self, data, replacement=None):
        super().__init__(data)
        self.name = 'synthetic.png'
        self.data, self.next = data, data if replacement is None else replacement
        self.path_reads, self.entered = 0, False
    def read(self, n=-1):
        self.entered = True
        return super().read(n)
    def read_bytes(self):
        result = self.next if self.entered else self.data
        self.entered = True
        self.path_reads += 1
        return result

def png(stage, a, b):
    # Raw RGB PNG encoded in memory. Size deliberately crosses both Pillow tile boundaries.
    def block(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind+body))
    w,h = 1025,99
    c,d = (bytes(color) for color in colors(stage))
    fill = bytes([1, 1, 1])
    assert fill not in (c,d) and c!=d and 0 <= a+b <= w*h
    data=c*a+d*b+fill*(w*h-a-b)
    rows=b''.join(b'\0'+data[i:i+3*w] for i in range(0,len(data),3*w))
    return b'\x89PNG\r\n\x1a\n'+block(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+block(b'IDAT',zlib.compress(rows))+block(b'IEND',b'')

def digest(b):
    return hashlib.sha256(b).hexdigest()

stat={'stable':0,'stable_saved':0,'stable_rejected':0,'swap_cases':0,'mismatch_before':0,'mismatch_after':0,'invalid_image':0}
def check_receipt(r, stage, empty, a, b, data):
    assert r=={'stage':stage,'empty':empty,'pixel_counts':[a,b],'expected_colors':colors(stage),'screenshot':'synthetic.png','sha256':digest(data)}
for stage in range(16):
    for a,b,empty,ok in [(50000,50000,False,True),(50001,50002,False,True),(50001,49999,False,False),(49999,50000,False,False),(0,0,True,True),(1,0,True,False),(0,1,True,False),(0,0,False,False),(50000,50000,True,False)]:
        raw=png(stage,a,b)
        f=Frame(raw)
        counts,new=inspect_capture(f,stage,empty)
        old=old_fresh(Frame(raw),stage,empty)
        assert counts==[a,b] and f.path_reads==1 and new==old and (new is not None)==ok
        if ok: check_receipt(new,stage,empty,a,b,raw)
        else: stat['stable_rejected']+=1
        stat['stable']+=1
        if not empty:
            try:
                saved=old_saved(Frame(raw),stage)
                assert saved==new and ok
            except RuntimeError as error:
                assert not ok and str(error)==f'saved initial stage {stage} was not painted'
            stat['stable_saved']+=1
    for empty in (True,False):
        n=0 if empty else 50000
        m=50000-n
        original,replacement=png(stage,n,n),png(stage,m,m)
        for old in ([old_fresh] if empty else [old_fresh,old_saved]):
            old_record=old(Frame(original,replacement),stage,empty) if old is old_fresh else old(Frame(original,replacement),stage)
            f=Frame(original,replacement)
            counts,new_record=inspect_capture(f,stage,empty)
            assert f.path_reads==1 and counts==[n,n] and old_record['pixel_counts']==counts
            check_receipt(new_record,stage,empty,n,n,original)
            assert old_record['sha256']==digest(replacement) and digest(original)!=digest(replacement)
            stat['swap_cases']+=1
            stat['mismatch_before']+=int(old_record['sha256']!=digest(original))
            stat['mismatch_after']+=int(new_record['sha256']!=digest(original))
            if stage==0 and not empty:
                witness=dict(stage=stage,counts=counts,replacement_counts=[m,m],before=old_record['sha256'],after=new_record['sha256'],original=digest(original),replacement=digest(replacement))
for func in (old_fresh,old_saved,inspect_capture):
    try: func(Frame(b"not a png"),0)
    except UnidentifiedImageError: stat['invalid_image']+=1
    else: raise AssertionError('invalid image accepted')
print(json.dumps(dict(python=sys.version.split()[0],pillow=PIL.__version__,counts=stat,witness=witness),sort_keys=True))
