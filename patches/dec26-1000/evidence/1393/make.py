for name,chunk,count in [('raw-big.json',b'A'*1048576,32),('escaped-big.json',b'\\n'*524288,16)]:
 with open(name,'wb') as f:
  f.write(b'{"data":{"info":{"id":"stress"},"messages":[{"files":[{"data":"')
  for _ in range(count):f.write(chunk)
  f.write(b'","mime":"image/png"}],"metadata":{"ignored":[{"value":"hello"}]},"text":"hello","type":"user"}]}}')
