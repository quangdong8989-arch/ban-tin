# -*- coding: utf-8 -*-
"""
DOC TIN - Cong cu doc tin thoi su, chinh tri, kinh te da phan loai.
Chay:  py doc_tin.py          -> lay tin, tao file tin_tuc.html va mo ra
       py doc_tin.py --kiem   -> kiem tra tung nguon RSS con song hay khong
Chi dung thu vien co san cua Python, khong can cai them gi.
"""
import sys, os, re, html, json, time, webbrowser, concurrent.futures as cf
import urllib.request, urllib.parse, gzip, unicodedata
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta

VN = timezone(timedelta(hours=7))
THU_MUC = os.path.dirname(os.path.abspath(__file__))
FILE_HTML = os.path.join(THU_MUC, "tin_tuc.html")
SO_NGAY_GIU = 3  # chi lay tin trong 3 ngay gan nhat

# ---------------- NGUON TIN (ten bao, chuyen muc goc, link RSS) ----------------
NGUON = [
    ("VnExpress", "Thời sự",   "https://vnexpress.net/rss/thoi-su.rss"),
    ("VnExpress", "Kinh tế",   "https://vnexpress.net/rss/kinh-doanh.rss"),
    ("VnExpress", "Thế giới",  "https://vnexpress.net/rss/the-gioi.rss"),
    ("VnExpress", "Pháp luật", "https://vnexpress.net/rss/phap-luat.rss"),
    ("VnExpress", "Bất động sản", "https://vnexpress.net/rss/bat-dong-san.rss"),
    ("Tuổi Trẻ",  "Thời sự",   "https://tuoitre.vn/rss/thoi-su.rss"),
    ("Tuổi Trẻ",  "Kinh tế",   "https://tuoitre.vn/rss/kinh-doanh.rss"),
    ("Tuổi Trẻ",  "Thế giới",  "https://tuoitre.vn/rss/the-gioi.rss"),
    ("Tuổi Trẻ",  "Pháp luật", "https://tuoitre.vn/rss/phap-luat.rss"),
    ("Thanh Niên","Thời sự",   "https://thanhnien.vn/rss/thoi-su.rss"),
    ("Thanh Niên","Kinh tế",   "https://thanhnien.vn/rss/kinh-te.rss"),
    ("Thanh Niên","Thế giới",  "https://thanhnien.vn/rss/the-gioi.rss"),
    ("Dân trí",   "Thời sự",   "https://dantri.com.vn/rss/thoi-su.rss"),
    ("Dân trí",   "Kinh tế",   "https://dantri.com.vn/rss/kinh-doanh.rss"),
    ("Dân trí",   "Thế giới",  "https://dantri.com.vn/rss/the-gioi.rss"),
    ("Dân trí",   "Pháp luật", "https://dantri.com.vn/rss/phap-luat.rss"),
    ("Dân trí",   "Bất động sản", "https://dantri.com.vn/rss/bat-dong-san.rss"),
    ("Nhân Dân",  "Chính trị", "https://nhandan.vn/rss/chinhtri-1171.rss"),
    ("Nhân Dân",  "Kinh tế",   "https://nhandan.vn/rss/kinhte-1185.rss"),
    ("VietnamPlus","Chính trị","https://www.vietnamplus.vn/rss/chinhtri-291.rss"),
    ("VietnamPlus","Kinh tế",  "https://www.vietnamplus.vn/rss/kinhte-311.rss"),
    ("Báo Chính phủ","Thời sự", "https://baochinhphu.vn/thoi-su.rss"),
    # --- Luat, nghi dinh, thong tu moi ---
    ("Xây dựng chính sách (Chính phủ)", "Văn bản mới", "https://xaydungchinhsach.chinhphu.vn/chinh-sach-moi.rss"),
    ("Xây dựng chính sách (Chính phủ)", "Văn bản mới", "https://xaydungchinhsach.chinhphu.vn/home.rss"),
    ("Báo Chính phủ", "Văn bản mới", "https://baochinhphu.vn/chinh-sach-moi.rss"),
]
SO_NGAY_GIU_VAN_BAN = 30  # van ban phap luat giu lau hon tin thuong
# Bao Dong Nai chua co RSS: tin dia phuong duoc loc theo tu khoa tu cac bao tren.

# ---------------- BAO NUOC NGOAI (tu dich sang tieng Viet) ----------------
NGUON_NGOAI = [
    ("BBC",         "Thế giới", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("BBC",         "Kinh tế",  "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("BBC",         "Thế giới", "https://feeds.bbci.co.uk/news/world/asia/rss.xml"),
    ("Al Jazeera",  "Thế giới", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("The Guardian","Thế giới", "https://www.theguardian.com/world/rss"),
    ("The Guardian","Kinh tế",  "https://www.theguardian.com/business/rss"),
    ("NY Times",    "Thế giới", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
    ("NY Times",    "Kinh tế",  "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml"),
    ("CNBC",        "Kinh tế",  "https://www.cnbc.com/id/100727362/device/rss/rss.html"),
    ("DW",          "Thế giới", "https://rss.dw.com/rdf/rss-en-world"),
]
FILE_CACHE_DICH = os.path.join(THU_MUC, "bo_nho_dich.json")

# ---------------- PHAN LOAI THEO TU KHOA ----------------
# Moi bai co the thuoc nhieu nhom. Tu khoa viet thuong, so khop trong tieu de + tom tat.
NHOM = {
    "Chính trị": ["tổng bí thư", "bộ chính trị", "ban chấp hành trung ương", "trung ương đảng", "đại hội đảng",
                  "đảng ủy", "đảng bộ", "bí thư", "quốc hội", "đại biểu quốc hội", "chủ tịch nước", "thủ tướng",
                  "chính phủ", "nghị quyết", "kỳ họp", "bầu cử", "cán bộ", "tinh gọn bộ máy", "sáp nhập",
                  "chính quyền hai cấp", "chính quyền 2 cấp", "mặt trận tổ quốc", "kỷ luật đảng", "ủy ban kiểm tra",
                  "phó thủ tướng", "bộ trưởng", "ngoại giao", "đối ngoại", "tham nhũng", "lãng phí"],
    "Kinh tế": ["kinh tế", "gdp", "tăng trưởng", "lạm phát", "lãi suất", "ngân hàng", "tỷ giá", "chứng khoán",
                "vn-index", "xuất khẩu", "nhập khẩu", "đầu tư", "fdi", "doanh nghiệp", "thuế", "ngân sách",
                "giá vàng", "giá xăng", "giá điện", "tín dụng", "trái phiếu", "cổ phiếu", "thương mại", "hải quan",
                "giải ngân", "đầu tư công", "nông sản", "cà phê", "hồ tiêu", "điều", "cao su"],
    "Đất đai - BĐS": ["đất đai", "luật đất đai", "bất động sản", "nhà ở", "sổ đỏ", "giấy chứng nhận quyền sử dụng",
                      "thu hồi đất", "bồi thường", "giải phóng mặt bằng", "giá đất", "bảng giá đất", "quy hoạch",
                      "chung cư", "dự án nhà", "tách thửa", "chuyển mục đích sử dụng đất"],
    "Luật – Văn bản mới": ["nghị định", "thông tư", "luật số", "toàn văn", "có hiệu lực", "hiệu lực từ",
                  "quy định mới", "chính sách mới", "nghị quyết số", "quyết định số", "dự thảo luật", "dự thảo nghị định",
                  "bãi bỏ", "sửa đổi, bổ sung", "/nđ-cp", "/tt-", "/qh1", "/qđ-ttg", "-qđ/tw", "luật đất đai",
                  "thông qua luật", "ban hành luật", "văn bản quy phạm"],
    "Pháp luật": ["khởi tố", "bắt giam", "tạm giam", "truy tố", "xét xử", "phiên tòa", "tòa án", "viện kiểm sát",
                  "công an", "lừa đảo", "điều tra", "xử phạt", "bị bắt", "án tù", "tử hình"],
    "Thế giới": ["mỹ", "trung quốc", "nga", "ukraine", "châu âu", "eu ", "nhật bản", "hàn quốc", "asean",
                 "liên hợp quốc", "israel", "iran", "trump", "nato", "ấn độ", "thế giới"],
    "Đồng Nai - Bình Phước": ["đồng nai", "bình phước", "bù gia mập", "phước long", "bù đăng", "bù đốp",
                              "đồng xoài", "biên hòa", "long thành", "chơn thành", "lộc ninh"],
}
NHOM_MAC_DINH = {"Thời sự": "Chính trị", "Chính trị": "Chính trị", "Chính sách": "Chính trị",
                 "Kinh tế": "Kinh tế", "Bất động sản": "Đất đai - BĐS", "Pháp luật": "Pháp luật",
                 "Thế giới": "Thế giới", "Địa phương": "Đồng Nai - Bình Phước",
                 "Văn bản mới": "Luật – Văn bản mới"}
THU_TU_NHOM = ["Chính trị", "Kinh tế", "Luật – Văn bản mới", "Đất đai - BĐS", "Pháp luật",
               "Đồng Nai - Bình Phước", "Thế giới"]


def tai(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0) DocTin/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = r.read()
    if d[:2] == b"\x1f\x8b":  # mot so bao tra ve du lieu nen gzip
        d = gzip.decompress(d)
    return d


def sach(s):
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    s = unicodedata.normalize("NFC", s)  # gop dau tieng Viet dang to hop thanh ky tu dung san
    return re.sub(r"\s+", " ", s).strip()


def anh_tu(s):
    m = re.search(r'<img[^>]+src="([^"]+)"', html.unescape(s or ""))
    return m.group(1) if m else ""


def doc_ngay(s):
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        d = None
        for dang in ("%m/%d/%Y %I:%M:%S %p", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
            try:
                d = datetime.strptime(s.strip(), dang)
                break
            except Exception:
                pass
        if d is None:
            try:
                d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
            except Exception:
                return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=VN)
    return d.astimezone(VN)


def ten(el):
    return el.tag.rsplit("}", 1)[-1].lower()


def lay_nguon(nguon, ngoai=False):
    """Doc RSS/RDF/Atom, khong phu thuoc namespace."""
    bao, muc, url = nguon
    goc = ET.fromstring(tai(url))
    bai = []
    for it in goc.iter():
        if ten(it) not in ("item", "entry"):
            continue
        con = {}
        for c in it:
            k = ten(c)
            if k == "link" and c.get("href"):
                con.setdefault("link", c.get("href"))
            elif k == "enclosure" and c.get("url") and "image" in c.get("type", "image"):
                con.setdefault("anh", c.get("url"))
            elif k == "thumbnail" and c.get("url"):
                con.setdefault("anh", c.get("url"))
            elif k == "content" and c.get("url") and c.get("medium", "image") == "image":
                con.setdefault("anh", c.get("url"))
            elif c.text and k not in con:
                con[k] = c.text.strip()
        mo_ta_tho = con.get("description") or con.get("summary") or ""
        bai.append({
            "bao": bao, "muc": muc, "ngoai": ngoai,
            "tieu_de": sach(con.get("title")),
            "link": con.get("link", ""),
            "tom_tat": sach(mo_ta_tho)[:400],
            "anh": con.get("anh") or anh_tu(mo_ta_tho),
            "ngay": doc_ngay(con.get("pubdate") or con.get("date") or con.get("published") or con.get("updated")),
        })
    return bai[:30] if ngoai else bai


# ---------------- DICH SANG TIENG VIET ----------------
def dich(van_ban):
    """Dich may qua Google Translate (khong can khoa). Tra ve None neu loi."""
    q = urllib.parse.quote(van_ban)
    url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=vi&dt=t&q={q}"
    for lan in range(3):
        try:
            kq = json.loads(tai(url, timeout=15).decode("utf-8"))
            return "".join(doan[0] for doan in kq[0] if doan and doan[0])
        except Exception:
            time.sleep(1.5 * (lan + 1))
    return None


def dich_bai(ds_bai):
    try:
        bo_nho = json.load(open(FILE_CACHE_DICH, encoding="utf-8"))
    except Exception:
        bo_nho = {}

    def mot_bai(b):
        goc = b["tieu_de"] + "\n" + b["tom_tat"][:300]
        if goc not in bo_nho:
            kq = dich(goc)
            if kq is None:
                return
            bo_nho[goc] = kq
        phan = bo_nho[goc].split("\n", 1)
        b["tieu_de_goc"] = b["tieu_de"]
        b["tieu_de"] = unicodedata.normalize("NFC", phan[0].strip())
        b["tom_tat"] = unicodedata.normalize("NFC", phan[1].strip()) if len(phan) > 1 else ""
        b["da_dich"] = True

    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(mot_bai, ds_bai))
    # chi giu 3000 ban dich gan nhat cho file khoi phinh to
    bo_nho = dict(list(bo_nho.items())[-3000:])
    json.dump(bo_nho, open(FILE_CACHE_DICH, "w", encoding="utf-8"), ensure_ascii=False)


def phan_loai(b):
    van_ban = " " + (b["tieu_de"] + " " + b["tom_tat"]).lower() + " "
    nhom = set()
    for ten, tu in NHOM.items():
        diem = sum(1 for k in tu if k in van_ban)
        # Thế giới cần chắc chắn hơn vì tên nước hay xuất hiện trong tin kinh tế
        # Luat cung vay: tin thuong hay nhac "nghi quyet so..." ma khong phai tin van ban
        can = 2 if (ten == "Thế giới" and b["muc"] != "Thế giới") or \
                   (ten == "Luật – Văn bản mới" and b["muc"] != "Văn bản mới") else 1
        if diem >= can:
            nhom.add(ten)
    if not nhom or b["muc"] in ("Địa phương", "Thế giới", "Bất động sản", "Văn bản mới"):
        nhom.add(NHOM_MAC_DINH.get(b["muc"], "Chính trị"))
    return sorted(nhom, key=THU_TU_NHOM.index)


# ---------------- DE XUAT "NEN DOC" (cham diem tai cho, khong ton token) ----------------
SO_NEN_DOC = 30
DIEM_TU_KHOA = [  # (diem, ly do hien tren the, cac tu khoa)
    (4, "Cấp xã", ["cấp xã", "chính quyền hai cấp", "chính quyền 2 cấp", "chính quyền địa phương", "ubnd xã",
                   "chủ tịch xã", "cán bộ, công chức", "công chức cấp xã", "đơn vị hành chính"]),
    (2, "Lãnh đạo chủ chốt", ["tổng bí thư", "bộ chính trị", "ban bí thư", "ban chấp hành trung ương",
                              "hội nghị trung ương", "thủ tướng chính phủ", "thủ tướng phạm", "thủ tướng lê",
                              "chủ tịch quốc hội", "chủ tịch nước", "chỉ thị số", "kết luận số"]),
    (1, "Chính sách", ["hướng dẫn", "chế độ", "tiền lương", "phụ cấp", "tinh gọn", "sắp xếp"]),
]
DIEM_NHOM = {"Luật – Văn bản mới": (5, "Văn bản mới"), "Đồng Nai - Bình Phước": (4, "Địa phương"),
             "Đất đai - BĐS": (1, "Đất đai"), "Chính trị": (1, ""), "Kinh tế": (1, "")}


def tu_cua(t):
    return {w for w in chuan_hoa(t).split() if len(w) > 1}


def cham_diem(ds):
    """Gan b['diem'], b['ly_do']; danh dau top SO_NEN_DOC tin trong 48 gio la nen doc."""
    moc = (datetime.now(VN) - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M")
    moc_vb = (datetime.now(VN) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")  # van ban: 7 ngay
    gan = [b for b in ds if b["ngay"] >= (moc_vb if b["muc"] == "Văn bản mới" else moc)]
    # Dem so bao khac nhau cung dua mot su kien (tieu de giong nhau tren 40% so tu)
    tu = [tu_cua(b["tieu_de"]) for b in gan]
    for i, b in enumerate(gan):
        bao = {b["bao"]}
        for j, b2 in enumerate(gan):
            if i != j and b2["bao"] not in bao and tu[i] and tu[j]:
                if len(tu[i] & tu[j]) / len(tu[i] | tu[j]) >= 0.4:
                    bao.add(b2["bao"])
        b["so_bao"] = len(bao)
    for b in gan:
        vb = (b["tieu_de"] + " " + b["tom_tat"]).lower()
        diem, ly_do = 0, []
        for n in b["nhom"]:
            d, l = DIEM_NHOM.get(n, (0, ""))
            diem += d
            if l: ly_do.append(l)
        for d, l, tk in DIEM_TU_KHOA:
            if any(k in vb for k in tk):
                diem += d
                ly_do.append(l)
        if b["so_bao"] >= 2:
            diem += min(b["so_bao"] - 1, 4)
            ly_do.append(f"{b['so_bao']} báo cùng đưa")
        if b["ngoai"] or ("Thế giới" in b["nhom"] and "Đồng Nai - Bình Phước" not in b["nhom"]):
            diem -= 3  # uu tien tin trong nuoc
        if b["muc"] == "Văn bản mới" and re.search(r"\d+/20\d\d/|toàn văn|-qđ/tw|/qđ-ttg", vb):
            diem += 2  # ban thuc su la van ban (co so hieu)
            ly_do.append("Có số hiệu văn bản")
        b["diem"], b["ly_do"] = diem, ly_do
    # Moi su kien chi lay 1 bai dai dien
    chon, da_chon = [], []
    for b in sorted(gan, key=lambda x: (x["diem"], x["ngay"]), reverse=True):
        t = tu_cua(b["tieu_de"])
        if any(t and len(t & t2) / len(t | t2) >= 0.4 for t2 in da_chon):
            continue
        if b["muc"] == "Văn bản mới" and sum(x["muc"] == "Văn bản mới" for x in chon) >= 12:
            continue  # chua cho cho tin thoi su
        chon.append(b)
        da_chon.append(t)
        if len(chon) >= SO_NEN_DOC:
            break
    for b in chon:
        b["nen_doc"] = True


# ---------------- DOAN TRICH TU TRANG BAI (doc nhanh khoi mo trang) ----------------
FILE_CACHE_TRICH = os.path.join(THU_MUC, "bo_nho_trich.json")
SO_MOI_NHOM = 8  # ngoai tin Nen doc, lay trich doan cho 8 tin moi nhat moi muc
BO_QUA_P = ("bản quyền", "copyright", "©", "đăng ký nhận", "subscribe", "sign up", "cookie", "advertisement",
            "quảng cáo", "tải ứng dụng", "theo dõi chúng tôi", "follow us", "đường dây nóng")


def trich_doan(url, tom_tat="", toi_da=900):
    h = tai(url, timeout=12).decode("utf-8", "ignore")
    h = re.sub(r"(?is)<(script|style|noscript|figure|figcaption|aside|nav|footer|header|form)\b.*?</\1>", " ", h)
    doan, tong = [], 0
    for p in re.findall(r"(?is)<p\b[^>]*>(.*?)</p>", h):
        t = sach(p)
        if len(t) < 70 or any(k in t.lower() for k in BO_QUA_P):
            continue
        if t in doan or (tom_tat and (t[:60] in tom_tat or tom_tat[:60] in t)):
            continue  # trung voi tom tat da co
        doan.append(t)
        tong += len(t)
        if tong >= toi_da or len(doan) >= 4:
            break
    return doan


def lay_trich(ds):
    try:
        bo_nho = json.load(open(FILE_CACHE_TRICH, encoding="utf-8"))
    except Exception:
        bo_nho = {}
    chon, da = [], set()
    for b in [x for x in ds if x.get("nen_doc")] + \
             [x for n in THU_TU_NHOM for x in [y for y in ds if n in y["nhom"]][:SO_MOI_NHOM]]:
        if b["link"] not in da:
            da.add(b["link"])
            chon.append(b)

    def mot_bai(b):
        if b["link"] not in bo_nho:
            try:
                doan = trich_doan(b["link"], "" if b.get("da_dich") else b["tom_tat"])
            except Exception:
                return
            if doan and b["ngoai"]:
                dich_ra = dich("\n".join(doan))
                if not dich_ra:
                    return
                doan = [unicodedata.normalize("NFC", d.strip()) for d in dich_ra.split("\n") if d.strip()]
            bo_nho[b["link"]] = doan
        if bo_nho[b["link"]]:
            b["trich"] = bo_nho[b["link"]]

    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        list(ex.map(mot_bai, chon))
    bo_nho = dict(list(bo_nho.items())[-1500:])
    json.dump(bo_nho, open(FILE_CACHE_TRICH, "w", encoding="utf-8"), ensure_ascii=False)
    return sum(1 for b in chon if b.get("trich")), len(chon)


def chuan_hoa(t):
    return re.sub(r"[^\w]+", " ", t.lower()).strip()


def chay_tat_ca():
    tat_ca, loi = [], []
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        tuong_lai = {ex.submit(lay_nguon, n): n for n in NGUON}
        tuong_lai.update({ex.submit(lay_nguon, n, True): n for n in NGUON_NGOAI})
        for f in cf.as_completed(tuong_lai):
            n = tuong_lai[f]
            try:
                tat_ca += f.result()
            except Exception as e:
                loi.append(f"{n[0]} – {n[1]}: {type(e).__name__}")
    gioi_han = datetime.now(VN) - timedelta(days=SO_NGAY_GIU)
    gioi_han_vb = datetime.now(VN) - timedelta(days=SO_NGAY_GIU_VAN_BAN)
    da_co, ket_qua = set(), []
    for b in sorted(tat_ca, key=lambda x: x["ngay"] or datetime.min.replace(tzinfo=VN), reverse=True):
        if not b["tieu_de"] or not b["link"]:
            continue
        if b["ngay"] and b["ngay"] < (gioi_han_vb if b["muc"] == "Văn bản mới" else gioi_han):
            continue
        khoa = chuan_hoa(b["tieu_de"])
        if khoa in da_co:
            continue
        da_co.add(khoa)
        ket_qua.append(b)
    ngoai = [b for b in ket_qua if b["ngoai"]]
    if ngoai:
        print(f"Đang dịch {len(ngoai)} bài báo nước ngoài sang tiếng Việt...")
        dich_bai(ngoai)
    for b in ket_qua:
        b["nhom"] = phan_loai(b)
        b["ngay"] = b["ngay"].strftime("%Y-%m-%dT%H:%M") if b["ngay"] else ""
    cham_diem(ket_qua)
    print("Đang lấy đoạn trích bài viết...")
    co, tong = lay_trich(ket_qua)
    print(f"  Có đoạn trích: {co}/{tong} bài")
    return ket_qua, loi


def kiem_nguon():
    for n in NGUON + NGUON_NGOAI:
        try:
            print(f"OK   {len(lay_nguon(n)):3d} bai  {n[0]} – {n[1]}")
        except Exception as e:
            print(f"LOI  {n[0]} – {n[1]}  {n[2]}  ({type(e).__name__}: {e})")


def tao_html(bai, loi):
    mau = open(os.path.join(THU_MUC, "giao_dien.html"), encoding="utf-8").read()
    du_lieu = {"bai": bai, "loi": loi, "nhom": THU_TU_NHOM,
               "luc": datetime.now(VN).strftime("%H:%M ngày %d/%m/%Y")}
    js = json.dumps(du_lieu, ensure_ascii=False).replace("</", "<\\/")
    with open(FILE_HTML, "w", encoding="utf-8") as f:
        f.write(mau.replace("/*__DU_LIEU__*/null", js))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if "--kiem" in sys.argv:
        kiem_nguon()
        sys.exit()
    if "--ra" in sys.argv:  # dung tren GitHub: py doc_tin.py --ra site  -> site/index.html
        thu_muc_ra = sys.argv[sys.argv.index("--ra") + 1]
        os.makedirs(thu_muc_ra, exist_ok=True)
        FILE_HTML = os.path.abspath(os.path.join(thu_muc_ra, "index.html"))
    t = time.time()
    print("Đang lấy tin từ", len(NGUON), "nguồn...")
    bai, loi = chay_tat_ca()
    tao_html(bai, loi)
    print(f"Xong: {len(bai)} bài, {len(loi)} nguồn lỗi, {time.time()-t:.1f} giây.")
    print("File:", FILE_HTML)
    if "--khong-mo" not in sys.argv and "--ra" not in sys.argv:
        webbrowser.open("file:///" + FILE_HTML.replace("\\", "/"))
