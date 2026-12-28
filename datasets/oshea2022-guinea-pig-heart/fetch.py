"""Pull single files out of the 43 GB O'Shea 2022 figshare zip by byte range.

Usage: fetch.py OUT_DIR "<path inside the zip>" [...]
figshare download links expire in about 10 s, so a fresh link is resolved per file.
"""
import requests, sys, struct, zlib, os
from remotezip import RemoteZip
SRC="https://ndownloader.figshare.com/files/31724747"
u=requests.get(SRC,headers={"Range":"bytes=0-9"},allow_redirects=True,timeout=60).url
with RemoteZip(u) as z:
    info={i.filename:i for i in z.infolist()}
for n in sys.argv[2:]:
    i=info[n]; out=os.path.join(sys.argv[1],os.path.basename(n))
    if os.path.exists(out) and os.path.getsize(out)==i.file_size: print("have",n); continue
    a=i.header_offset; b=a+30+len(n.encode())+4096+i.compress_size
    r=requests.get(SRC,headers={"Range":f"bytes={a}-{b}"},allow_redirects=True,timeout=900)
    d=r.content; assert d[:4]==b'PK\x03\x04', r.status_code
    nl,el=struct.unpack('<HH',d[26:30]); body=d[30+nl+el:30+nl+el+i.compress_size]
    raw=body if i.compress_type==0 else zlib.decompress(body,-15)
    assert len(raw)==i.file_size
    open(out,'wb').write(raw); print("ok",n,len(raw))
