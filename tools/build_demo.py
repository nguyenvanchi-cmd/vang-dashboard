# Dựng site/demo/index.html từ bản nguồn demo-terminal/index.html (bản nguồn là đoạn HTML không có <html>/<head>).
# Cách chạy (từ thư mục repo-vang):  python tools/build_demo.py ../demo-terminal/index.html site/demo/index.html
import io, sys
src, dst = sys.argv[1], sys.argv[2]
s = io.open(src, encoding='utf-8').read()
i = s.index('</style>') + len('</style>')
head, body = s[:i], s[i:]
head = head.replace('<meta charset="utf-8">',
    '<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n<meta name="robots" content="noindex">', 1)
out = '<!doctype html>\n<html lang="vi">\n<head>\n' + head + '\n</head>\n<body>' + body + '\n</body>\n</html>\n'
io.open(dst, 'w', encoding='utf-8', newline='\n').write(out)
print(len(out))
