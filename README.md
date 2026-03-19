# QPMC System — Python Server

## Render.com ga deploy (Internet uchun, BEPUL)

### 1. GitHub ga yuklash
GitHub da yangi repo yarating: qpmc-python

PyCharm Terminal da:
```
git init
git add .
git commit -m "QPMC Server"
git branch -M main
git remote add origin https://github.com/SIZNING_USERNAME/qpmc-python.git
git push -u origin main
```

### 2. Render.com da deploy
1. render.com — GitHub bilan kiring
2. New — Web Service
3. qpmc-python repo tanlang
4. Build command: pip install -r requirements.txt
5. Start command: python server.py
6. Environment: JWT_SECRET = qpmc2026_maxfiy_kalit
7. Create Web Service

URL: https://qpmc-xxxx.onrender.com

## Lokal ishlatish
```
pip install -r requirements.txt
python server.py
```
http://localhost:5000

## Login
admin/admin123, m/mpass, p/ppass, q/qpass, k/kpass
r/rpass, b/bpass, s/spass, t/tpass, o/opass
