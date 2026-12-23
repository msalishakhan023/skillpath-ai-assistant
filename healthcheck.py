import sys, urllib.request
try:
    urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4)
except Exception:
    sys.exit(1)
