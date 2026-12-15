#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build.py - Lucknow PG & Hostel Finder static site builder.
Standard library only. Reads data.csv, writes dist/.

Expected data.csv columns (extra columns ignored, missing ones get defaults):
    slug, locality, locality_slug, pincode, service, landmark,
    price_min, price_max, turnaround, name

Run:  python build.py
"""

import csv
import html
import json
import math
import os
import shutil
from collections import OrderedDict, defaultdict
from datetime import date

# ----------------------------------------------------------------------------
# LOCKED CONSTANTS
# ----------------------------------------------------------------------------
SITE_URL = "https://lucknow-pgfinder.pages.dev"
SITE_NAME = "Lucknow PG & Hostel Finder – Verified Hostels, PG & Rooms Index"
CITY_NAME = "Lucknow"
STATE_NAME = "Uttar Pradesh"
DEFAULT_PHONE = "919827060887"
DISPLAY_PHONE = "+91 9827060887"
VIP_COUPON = "VIP150LUCKNOW"

SISTER_SITES = [
    ("Kota PG Finder", "https://kota-pgfinder.pages.dev/"),
    ("Indore PG Finder", "https://indore-pgfinder.pages.dev/"),
    ("Bhubaneswar PG Finder", "https://bbsr-pgfinder.netlify.app/"),
]

DATA_FILE = "data.csv"
OUT_DIR = "dist"
SITEMAP_CHUNK = 1000
HOME_RENT_RANGE = "₹3,500 to ₹20,000 / month"
DEFAULT_CATEGORIES = ["Boys PG", "Girls Hostel", "Co-Living", "1RK Flat"]

TODAY = date.today()
TODAY_ISO = TODAY.isoformat()
TODAY_HUMAN = TODAY.strftime("%d %B %Y")


# ----------------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------------
def esc(s):
    return html.escape(str(s), quote=True)


def slugify(s):
    out = []
    for ch in str(s).lower().strip():
        if ch.isalnum():
            out.append(ch)
        elif out and out[-1] != "-":
            out.append("-")
    return "".join(out).strip("-")


def to_int(v, default):
    try:
        return int(float(str(v).replace(",", "").replace("₹", "").strip()))
    except (ValueError, TypeError):
        return default


def inr(n):
    """Indian digit grouping: 1234567 -> ₹12,34,567"""
    n = int(n)
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return "₹" + ("-" if n < 0 else "") + s


def jsonld(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def wa_link(text=None):
    base = "https://wa.me/" + DEFAULT_PHONE
    if text:
        from urllib.parse import quote
        return base + "?text=" + quote(text, safe="")
    return base


# ----------------------------------------------------------------------------
# SHARED ASSETS (style.css + app.js) - written once, cached by the browser
# ----------------------------------------------------------------------------
CSS = """
*{box-sizing:border-box}body{margin:0;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#1c2330;background:#f6f8fb;padding-bottom:70px}
a{color:#0b6e4f}.w{max-width:860px;margin:0 auto;padding:0 14px}
header.top{background:#0b6e4f;color:#fff;padding:10px 0}header.top a{color:#fff;text-decoration:none;font-weight:700}
nav.bc{font-size:13px;margin:12px 0;color:#566}nav.bc a{text-decoration:none}
h1{font-size:25px;line-height:1.25;margin:6px 0}h2{font-size:19px;margin:0 0 8px}
.badge{display:inline-block;font-size:12px;padding:3px 9px;border-radius:99px;background:#e3f6ec;color:#0b6e4f;margin:0 6px 6px 0;font-weight:600}
.card{background:#fff;border:1px solid #e3e8ef;border-radius:12px;padding:14px;margin:14px 0}
.qa{border-left:5px solid #0b6e4f;background:#f0faf5}
.btn{display:inline-block;border:0;border-radius:9px;padding:11px 16px;font-size:15px;font-weight:700;text-decoration:none;cursor:pointer;margin:4px 4px 4px 0;color:#fff;background:#0b6e4f}
.btn.wa{background:#1faa59}.btn.call{background:#1d4ed8}.btn.alt{background:#fff;color:#0b6e4f;border:2px solid #0b6e4f}
.btn.sel{background:#0b6e4f;color:#fff}.btn.off{background:#fff;color:#0b6e4f;border:2px solid #0b6e4f}
.sp{background:#fff7e6;border:2px dashed #e59a00}.sp b.hot{color:#c2410c}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{border:1px solid #dde3ec;padding:7px;text-align:left}th{background:#eef3f9}
input[type=range]{width:100%}select,input[type=text]{width:100%;padding:10px;border:1px solid #c7d0dd;border-radius:8px;font-size:15px}
.tot{font-size:22px;font-weight:800;color:#0b6e4f}
ul.l{padding-left:18px;margin:6px 0}ul.l li{margin:3px 0}
ul.cols{columns:2;column-gap:18px;padding-left:18px}@media(max-width:560px){ul.cols{columns:1}}
.grid{display:flex;flex-wrap:wrap;gap:6px}.grid a{background:#fff;border:1px solid #dde3ec;border-radius:8px;padding:6px 10px;text-decoration:none;font-size:14px}
.cp{display:none;font-size:20px;font-weight:800;letter-spacing:1px;background:#fff;border:2px dashed #1faa59;padding:8px 12px;border-radius:8px;margin-top:8px;text-align:center}
.sticky{position:fixed;left:0;right:0;bottom:0;display:flex;gap:8px;padding:8px;background:#fff;border-top:1px solid #dde3ec;z-index:9}
.sticky a{flex:1;text-align:center;margin:0}
footer{font-size:13px;color:#566;padding:18px 0}
@media(min-width:861px){.sticky{display:none}body{padding-bottom:0}}
"""

JS = r"""
/* Lucknow PG Finder - shared behaviour. Edit SPONSORS to sell a locality's pages without rebuilding.
   Example:
   SPONSORS["gomti-nagar"] = {name:"Sharma Boys PG", phone:"919999999999"};
*/
(function () {
  var OWNER_PHONE = "919827060887";
  var COUPON = "VIP150LUCKNOW";
  var SPONSORS = {};

  function $(id) { return document.getElementById(id); }
  function inr(n) { return "₹" + Math.round(n).toString().replace(/\B(?=(\d{3})(?!\d))/g, ","); }
  var root = $("pg");
  var unlocked = false;

  // ---- live date -------------------------------------------------------
  var d = $("upd");
  if (d) {
    var m = ["January","February","March","April","May","June","July","August","September","October","November","December"];
    var t = new Date();
    d.textContent = ("0" + t.getDate()).slice(-2) + " " + m[t.getMonth()] + " " + t.getFullYear();
  }

  if (!root) { initSearch(); return; }

  var loc = root.getAttribute("data-loc") || "Lucknow";
  var locSlug = root.getAttribute("data-locslug") || "";
  var pmin = parseInt(root.getAttribute("data-min"), 10) || 3500;
  var pmax = parseInt(root.getAttribute("data-max"), 10) || 20000;
  var page = root.getAttribute("data-page") || "";
  var phone = OWNER_PHONE;
  var sp = SPONSORS[locSlug];
  if (sp && sp.phone) {
    phone = sp.phone;
    var sn = $("spName");
    if (sn) { sn.textContent = "Sponsored by " + (sp.name || "Verified Owner") + " – direct owner enquiries"; sn.style.display = "block"; }
    var sb = $("sponsorBox");
    if (sb) { sb.style.display = "none"; }
    var tels = document.querySelectorAll("a.tel");
    for (var i = 0; i < tels.length; i++) tels[i].href = "tel:+" + phone;
  }

  function wa(text) {
    if (unlocked) text += "\nCoupon: " + COUPON + " (Zero Brokerage + Rs.500 first-month discount)";
    return "https://wa.me/" + phone + "?text=" + encodeURIComponent(text);
  }
  function refreshStickyWa() {
    var s = document.querySelectorAll("a.wa-dyn");
    for (var i = 0; i < s.length; i++) s[i].href = wa("Hi, I am looking for a PG/Hostel in " + loc + ", Lucknow (" + page + ").");
  }
  refreshStickyWa();

  // ---- rent & deposit calculator --------------------------------------
  var rent = $("rent"), share = $("share"), food = $("food");
  if (rent && share && food) {
    var MULT = { Single: 1.25, Double: 1.0, Triple: 0.85 };
    var MESS = 2500;      // monthly food/mess add-on (edit to taste)
    var DEPOSIT_MONTHS = 1; // refundable security deposit in months of rent
    rent.min = pmin; rent.max = pmax; rent.step = 100;
    rent.value = Math.round((pmin + pmax) / 2 / 100) * 100;
    var calc = function () {
      var base = parseInt(rent.value, 10);
      var r = base * (MULT[share.value] || 1);
      var f = food.checked ? MESS : 0;
      var dep = r * DEPOSIT_MONTHS;
      var tot = r + f + dep;
      $("rentV").textContent = inr(base);
      $("rOut").textContent = inr(r);
      $("fOut").textContent = inr(f);
      $("dOut").textContent = inr(dep);
      $("tOut").textContent = inr(tot);
      var msg = "Hi, rent quote request for " + loc + ", Lucknow (" + page + ")\n" +
        "Sharing: " + share.value + "\nFood/Mess: " + (food.checked ? "Yes" : "No") +
        "\nMonthly rent: " + inr(r) + "\nSecurity deposit: " + inr(dep) +
        "\nTotal first-month move-in cost: " + inr(tot) + "\nPlease share availability.";
      $("calcWa").href = wa(msg);
    };
    rent.oninput = calc; share.onchange = calc; food.onchange = calc;
    window.__calc = calc; calc();
  }

  // ---- 2-step lead builder --------------------------------------------
  var cat = "Boys PG", mv = "Immediate";
  function pick(cls, setter) {
    var b = document.querySelectorAll("button." + cls);
    for (var i = 0; i < b.length; i++) {
      b[i].onclick = function () {
        for (var j = 0; j < b.length; j++) b[j].className = cls + " btn off";
        this.className = cls + " btn sel";
        setter(this.getAttribute("data-v")); build();
      };
    }
  }
  function build() {
    var g = $("leadGo");
    if (!g) return;
    g.href = wa("Hi, I need a " + cat + " in " + loc + ", Lucknow. Move-in: " + mv + ". Page: " + page);
  }
  pick("cat", function (v) { cat = v; });
  pick("mv", function (v) { mv = v; });
  build();

  // ---- sponsor claim ---------------------------------------------------
  var claim = $("claim");
  if (claim) {
    claim.href = "https://wa.me/" + OWNER_PHONE + "?text=" + encodeURIComponent(
      "Namaste, mujhe " + loc + " (Lucknow) ka exclusive PG/Hostel sponsor spot chahiye. Details bhejiye.");
  }

  // ---- viral group-share coupon unlock --------------------------------
  var sb2 = $("shareBtn");
  if (sb2) {
    sb2.onclick = function () {
      var url = "https://" + location.host + location.pathname;
      var text = "Lucknow PG & Hostel rate guide (" + loc + "): zero brokerage, direct owners. " + url;
      window.open("https://wa.me/?text=" + encodeURIComponent(text), "_blank");
      sb2.disabled = true; sb2.textContent = "Unlocking your coupon...";
      setTimeout(function () {
        unlocked = true;
        var c = $("cp");
        c.style.display = "block";
        c.textContent = COUPON + " – Zero Brokerage + ₹500 off first month";
        sb2.textContent = "Coupon unlocked ✔ (auto-added to your enquiry)";
        refreshStickyWa();
        if (window.__calc) window.__calc();
        build();
      }, 2500);
    };
  }

  function initSearch() {}
})();

/* Homepage live search (locality / pincode / category) */
(function () {
  var q = document.getElementById("q");
  if (!q) return;
  var items = document.querySelectorAll("[data-s]");
  q.oninput = function () {
    var v = q.value.toLowerCase().trim();
    for (var i = 0; i < items.length; i++) {
      items[i].style.display = (!v || items[i].getAttribute("data-s").indexOf(v) > -1) ? "" : "none";
    }
  };
  var chips = document.querySelectorAll("button.chip");
  for (var i = 0; i < chips.length; i++) {
    chips[i].onclick = function () { q.value = this.getAttribute("data-v"); q.oninput(); q.focus(); };
  }
})();
"""


# ----------------------------------------------------------------------------
# PAGE SHELL
# ----------------------------------------------------------------------------
def head(title, desc, canonical, extra_ld=""):
    return (
        '<!DOCTYPE html><html lang="en-IN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{esc(title)}</title>"
        f'<meta name="description" content="{esc(desc)}">'
        f'<link rel="canonical" href="{esc(canonical)}" />'
        '<meta name="robots" content="index,follow,max-snippet:-1">'
        f'<meta property="og:type" content="website"><meta property="og:title" content="{esc(title)}">'
        f'<meta property="og:description" content="{esc(desc)}">'
        f'<meta property="og:url" content="{esc(canonical)}">'
        f'<meta property="og:site_name" content="{esc(SITE_NAME)}">'
        '<meta property="og:locale" content="en_IN">'
        '<meta name="twitter:card" content="summary">'
        '<link rel="stylesheet" href="/assets/style.css">'
        f"{extra_ld}</head><body>"
    )


def top_bar():
    return (
        '<header class="top"><div class="w">'
        f'<a href="/">🏠 {esc(CITY_NAME)} PG &amp; Hostel Finder</a>'
        "</div></header>"
    )


def sticky_bar():
    return (
        '<div class="sticky">'
        f'<a class="btn call tel" href="tel:+{DEFAULT_PHONE}">📞 Call</a>'
        f'<a class="btn wa wa-dyn" href="https://wa.me/{DEFAULT_PHONE}">💬 WhatsApp</a>'
        "</div>"
    )


def footer():
    sisters = " · ".join(f'<a href="{u}" rel="noopener">{esc(n)}</a>' for n, u in SISTER_SITES)
    return (
        f'<footer><div class="w"><p>Sister portals: {sisters}</p>'
        f"<p>© {TODAY.year} {esc(SITE_NAME)}. Rates are indicative; confirm with the owner before paying any deposit. "
        f"Helpline {esc(DISPLAY_PHONE)}.</p></div></footer>"
        '<script src="/assets/app.js" defer></script></body></html>'
    )


# ----------------------------------------------------------------------------
# LOAD DATA
# ----------------------------------------------------------------------------
def load_rows():
    if not os.path.exists(DATA_FILE):
        raise SystemExit(f"ERROR: {DATA_FILE} not found next to build.py")
    rows = []
    seen = set()
    with open(DATA_FILE, newline="", encoding="utf-8-sig") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
            locality = r.get("locality") or "Lucknow"
            service = r.get("service") or r.get("category") or "PG & Hostel"
            pincode = (r.get("pincode") or "226001")[:6]
            landmark = r.get("landmark") or f"{locality} Main Road"
            slug = slugify(r.get("slug") or f"{service}-in-{locality}-{landmark}-{pincode}-{i}")
            if slug in seen:
                slug = f"{slug}-{i}"
            seen.add(slug)
            pmin = to_int(r.get("price_min"), 3500)
            pmax = to_int(r.get("price_max"), 20000)
            if pmax < pmin:
                pmin, pmax = pmax, pmin
            if pmax == pmin:
                pmax = pmin + 1000
            rows.append({
                "slug": slug,
                "locality": locality,
                "locslug": slugify(r.get("locality_slug") or locality),
                "pincode": pincode,
                "service": service,
                "landmark": landmark,
                "pmin": pmin,
                "pmax": pmax,
                "turnaround": r.get("turnaround") or "Same-day site visit",
                "name": r.get("name") or f"{service} in {locality}",
            })
    return rows


# ----------------------------------------------------------------------------
# PAGE BUILDERS
# ----------------------------------------------------------------------------
def landing_page(row, same_loc, near_pages):
    slug = row["slug"]
    url = f"{SITE_URL}/{slug}/"
    loc, svc = row["locality"], row["service"]
    pr = f"{inr(row['pmin'])} – {inr(row['pmax'])} / month"
    title = f"{svc} in {loc}, {CITY_NAME} {row['pincode']} | {pr}"[:110]
    desc = (f"{svc} near {row['landmark']}, {loc}, {CITY_NAME} ({row['pincode']}). Rent {pr}. "
            f"Zero brokerage, direct owner contact. Call {DISPLAY_PHONE}.")[:300]

    faqs = [
        (f"What is the rent for {svc} in {loc}, {CITY_NAME}?",
         f"Rent for {svc} in {loc} typically ranges from {inr(row['pmin'])} to {inr(row['pmax'])} per month depending on sharing type and food."),
        (f"Is there brokerage for PG in {loc}?",
         "No. Listings here are direct-owner enquiries with zero brokerage."),
        (f"How fast can I visit a {svc} near {row['landmark']}?",
         f"{row['turnaround']}. Call or WhatsApp {DISPLAY_PHONE} to book a visit."),
    ]
    ld_faq = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs],
    }
    ld_biz = {
        "@context": "https://schema.org", "@type": "LocalBusiness",
        "name": f"{row['name']} – {loc}, {CITY_NAME}",
        "url": url, "telephone": "+" + DEFAULT_PHONE,
        "priceRange": f"{inr(row['pmin'])}-{inr(row['pmax'])}",
        "address": {"@type": "PostalAddress", "addressLocality": loc,
                    "addressRegion": STATE_NAME, "postalCode": row["pincode"], "addressCountry": "IN"},
        "areaServed": f"{loc}, {CITY_NAME}",
    }
    ld = (f'<script type="application/ld+json">{jsonld(ld_faq)}</script>'
          f'<script type="application/ld+json">{jsonld(ld_biz)}</script>')

    h = [head(title, desc, url, ld), top_bar()]
    h.append('<main class="w">')
    h.append(
        f'<nav class="bc"><a href="/">Home</a> › <a href="/{esc(row["locslug"])}/">{esc(loc)}</a> › {esc(svc)}</nav>'
        f"<h1>{esc(svc)} in {esc(loc)}, {esc(CITY_NAME)} – {esc(row['landmark'])} ({esc(row['pincode'])})</h1>"
        f'<span class="badge">Updated: <span id="upd">{TODAY_HUMAN}</span></span>'
        '<span class="badge">✔ Verified Listing</span><span class="badge">Zero Brokerage</span>'
    )
    # root data container
    h.append(
        f'<div id="pg" data-loc="{esc(loc)}" data-locslug="{esc(row["locslug"])}" '
        f'data-min="{row["pmin"]}" data-max="{row["pmax"]}" data-page="{esc(slug)}"></div>'
        '<div id="spName" class="badge" style="display:none"></div>'
    )
    # Quick answer
    h.append(
        '<section class="card qa"><h2>Quick Answer</h2>'
        f"<p><b>{esc(svc)} in {esc(loc)}, {esc(CITY_NAME)}</b> costs <b>{esc(pr)}</b>. "
        f"Located near <b>{esc(row['landmark'])}</b>, pincode <b>{esc(row['pincode'])}</b>. "
        f"Turnaround: <b>{esc(row['turnaround'])}</b>. "
        "Direct owner contact – <b>zero brokerage</b>.</p>"
        f'<a class="btn call tel" href="tel:+{DEFAULT_PHONE}">📞 Call {esc(DISPLAY_PHONE)}</a>'
        f'<a class="btn wa wa-dyn" href="https://wa.me/{DEFAULT_PHONE}">💬 WhatsApp</a></section>'
    )
    # Calculator
    h.append(
        '<section class="card" id="calc"><h2>Live PG Rent &amp; Deposit Calculator</h2>'
        f'<label>Base monthly rent: <b id="rentV">{inr(row["pmin"])}</b></label>'
        f'<input type="range" id="rent" min="{row["pmin"]}" max="{row["pmax"]}" step="100" value="{row["pmin"]}">'
        '<p><label>Sharing type<select id="share"><option>Single</option><option selected>Double</option><option>Triple</option></select></label></p>'
        '<p><label><input type="checkbox" id="food"> Include Food / Mess (+₹2,500/mo)</label></p>'
        '<table><tr><td>Monthly rent</td><td id="rOut">–</td></tr><tr><td>Food / Mess</td><td id="fOut">–</td></tr>'
        '<tr><td>Security deposit (refundable, 1 month)</td><td id="dOut">–</td></tr></table>'
        '<p>Total first-month move-in cost: <span class="tot" id="tOut">–</span></p>'
        f'<a class="btn wa" id="calcWa" target="_blank" rel="noopener" href="https://wa.me/{DEFAULT_PHONE}">💬 Send Calculated Rent Quote on WhatsApp</a>'
        "</section>"
    )
    # Lead builder
    cats = "".join(
        f'<button type="button" class="cat btn {"sel" if i == 0 else "off"}" data-v="{esc(c)}">{esc(c)}</button>'
        for i, c in enumerate(DEFAULT_CATEGORIES))
    mvs = "".join(
        f'<button type="button" class="mv btn {"sel" if i == 0 else "off"}" data-v="{esc(m)}">{esc(m)}</button>'
        for i, m in enumerate(["Immediate", "This Week", "Next Month"]))
    h.append(
        '<section class="card"><h2>Get Matched in 2 Steps</h2>'
        f"<p><b>Step 1:</b> Select category</p><div>{cats}</div>"
        f"<p><b>Step 2:</b> Move-in time</p><div>{mvs}</div>"
        f'<a class="btn wa" id="leadGo" target="_blank" rel="noopener" href="https://wa.me/{DEFAULT_PHONE}">💬 Send Enquiry on WhatsApp</a>'
        "</section>"
    )
    # Sponsor box
    h.append(
        '<section class="card sp" id="sponsorBox">'
        f'<p><b class="hot">⚠ ONLY 1 EXCLUSIVE SPOT LEFT FOR {esc(loc)}</b> — 200 pages monopoly, '
        "direct student &amp; IT leads seedha WhatsApp par, zero commission.</p>"
        f"<p>Aap {esc(loc)} mein PG / Hostel owner hain? Apna naam aur number in 200 pages par lagwaiye.</p>"
        f'<a class="btn wa" id="claim" target="_blank" rel="noopener" href="https://wa.me/{DEFAULT_PHONE}">Claim This Area on WhatsApp</a>'
        "</section>"
    )
    # Comparison + checklist
    h.append(
        '<section class="card"><h2>Direct Owner vs Broker</h2><table>'
        "<tr><th>Point</th><th>Direct Owner</th><th>Broker</th></tr>"
        "<tr><td>Brokerage</td><td>Zero</td><td>Typically 1 month rent</td></tr>"
        "<tr><td>Mess food hygiene</td><td>Ask owner, inspect kitchen</td><td>Often unverified</td></tr>"
        "<tr><td>Owner verification</td><td>Meet owner, check ID</td><td>Middleman only</td></tr></table>"
        "<h2 style=\"margin-top:14px\">3-Point Safety Checklist</h2><ul class=\"l\">"
        "<li><b>Police verification &amp; ID</b> – complete it for every resident.</li>"
        "<li><b>Written mess &amp; refund policy</b> – get deposit and notice terms in writing.</li>"
        "<li><b>Physical / video room inspection</b> – see the exact room before paying.</li></ul></section>"
    )
    # Coupon
    h.append(
        '<section class="card"><h2>🎁 Unlock Zero Brokerage + ₹500 Off</h2>'
        "<p>Share this Lucknow PG rate guide in a WhatsApp group to unlock your coupon.</p>"
        '<button type="button" class="btn wa" id="shareBtn">Share on WhatsApp Groups to Unlock</button>'
        '<div class="cp" id="cp"></div></section>'
    )
    # FAQ
    h.append('<section class="card"><h2>FAQs</h2>' + "".join(
        f"<p><b>{esc(q)}</b><br>{esc(a)}</p>" for q, a in faqs) + "</section>")
    # Cross links
    same = "".join(f'<li><a href="/{esc(r["slug"])}/">{esc(r["service"])} near {esc(r["landmark"])}, {esc(r["locality"])}</a></li>' for r in same_loc)
    near = "".join(f'<li><a href="/{esc(r["slug"])}/">{esc(r["service"])} in {esc(r["locality"])} ({esc(r["pincode"])})</a></li>' for r in near_pages)
    h.append(
        f'<section class="card"><h2>More Hostels &amp; PGs in and around {esc(loc)}</h2>'
        f'<ul class="l">{same}{near}</ul>'
        f'<p><a href="/{esc(row["locslug"])}/">All {esc(loc)} listings</a> · '
        f'<a href="/pincode-{esc(row["pincode"])}/">Pincode {esc(row["pincode"])} listings</a></p></section>'
    )
    h.append("</main>" + sticky_bar() + footer())
    return "".join(h)


def hub_page(title, h1, desc, canonical, crumbs, intro, links):
    items = "".join(
        f'<li><a href="/{esc(s)}/">{esc(t)}</a></li>' for s, t in links)
    ld = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "name": title, "url": canonical,
        "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": SITE_URL + "/"},
    }
    return (
        head(title, desc, canonical, f'<script type="application/ld+json">{jsonld(ld)}</script>')
        + top_bar() + '<main class="w">'
        + f'<nav class="bc">{crumbs}</nav><h1>{esc(h1)}</h1>'
        + f'<span class="badge">Updated: <span id="upd">{TODAY_HUMAN}</span></span><span class="badge">Zero Brokerage</span>'
        + f'<section class="card qa"><p>{intro}</p>'
        + f'<a class="btn call tel" href="tel:+{DEFAULT_PHONE}">📞 Call {esc(DISPLAY_PHONE)}</a>'
        + f'<a class="btn wa" href="https://wa.me/{DEFAULT_PHONE}">💬 WhatsApp</a></section>'
        + f'<section class="card"><h2>{len(links)} listings</h2><ul class="cols">{items}</ul></section>'
        + "</main>" + sticky_bar() + footer()
    )


def home_page(localities, pincodes, categories, rows):
    url = SITE_URL + "/"
    desc = (f"Find verified PG, hostels, co-living and rooms in {CITY_NAME}. Rent {HOME_RENT_RANGE}. "
            f"Zero brokerage, direct owners. Call {DISPLAY_PHONE}.")
    ld = {
        "@context": "https://schema.org", "@type": "WebSite",
        "name": SITE_NAME, "url": url,
    }
    loc_html = "".join(
        f'<a data-s="{esc((n + " " + str(c)).lower())}" href="/{esc(s)}/">{esc(n)} ({c})</a>'
        for s, n, c in localities)
    pin_html = "".join(
        f'<a data-s="pincode {esc(p)}" href="/pincode-{esc(p)}/">{esc(p)} ({c})</a>'
        for p, c in pincodes)
    targets = {c: next((r["slug"] for r in rows if r["service"] == c), rows[0]["slug"]) for c in categories} if rows else {}; chips = "".join(f"<a class=\"chip btn alt\" data-s=\"{esc(c.lower())}\" href=\"/{esc(targets[c])}/\">{esc(c)}</a>" for c in categories if rows)
    sisters = "".join(f'<a href="{u}" rel="noopener">{esc(n)}</a>' for n, u in SISTER_SITES)
    return (
        head(SITE_NAME, desc, url, f'<script type="application/ld+json">{jsonld(ld)}</script>')
        + top_bar() + '<main class="w">'
        + f"<h1>{esc(CITY_NAME)} PG &amp; Hostel Finder – Boys PG, Girls Hostel, Co-Living &amp; Rooms</h1>"
        + f'<span class="badge">Updated: <span id="upd">{TODAY_HUMAN}</span></span><span class="badge">Zero Brokerage</span>'
        + f'<section class="card qa"><p>PG &amp; hostel rent in {esc(CITY_NAME)}: <b>{esc(HOME_RENT_RANGE)}</b>. '
        + "Direct owner contact, no brokerage.</p>"
        + f'<a class="btn call tel" href="tel:+{DEFAULT_PHONE}">📞 Call {esc(DISPLAY_PHONE)}</a>'
        + f'<a class="btn wa" href="https://wa.me/{DEFAULT_PHONE}">💬 WhatsApp</a></section>'
        + '<section class="card"><h2>Search locality, pincode or service</h2>'
        + '<input type="text" id="q" placeholder="e.g. Gomti Nagar, 226010, Girls Hostel" autocomplete="off">'
        + f"<p>{chips}</p></section>"
        + f'<section class="card"><h2>Top PG Categories</h2><p>{chips}</p></section>'
        + f'<section class="card"><h2>{len(localities)} Locality Hubs</h2><div class="grid">{loc_html}</div></section>'
        + f'<section class="card"><h2>{len(pincodes)} Pincode Hubs</h2><div class="grid">{pin_html}</div></section>'
        + f'<section class="card"><h2>Sister Portals</h2><div class="grid">{sisters}</div></section>'
        + "</main>" + sticky_bar() + footer()
    )


# ----------------------------------------------------------------------------
# SITEMAPS
# ----------------------------------------------------------------------------
def build_sitemaps(urls):
    n = math.ceil(len(urls) / SITEMAP_CHUNK)
    for i in range(n):
        chunk = urls[i * SITEMAP_CHUNK:(i + 1) * SITEMAP_CHUNK]
        body = "".join(
            f"<url><loc>{esc(u)}</loc><lastmod>{TODAY_ISO}</lastmod></url>" for u in chunk)
        write(os.path.join(OUT_DIR, f"sitemap-{i + 1}.xml"),
              '<?xml version="1.0" encoding="UTF-8"?>\n'
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
              f"{body}</urlset>")
    idx = "".join(
        f"<sitemap><loc>{SITE_URL}/sitemap-{i + 1}.xml</loc><lastmod>{TODAY_ISO}</lastmod></sitemap>"
        for i in range(n))
    write(os.path.join(OUT_DIR, "sitemap.xml"),
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          f"{idx}</sitemapindex>")
    return n


# ----------------------------------------------------------------------------
# MAIN
# ----------------------------------------------------------------------------
def main():
    rows = load_rows()
    print(f"Loaded {len(rows)} rows")

    if os.path.isdir(OUT_DIR):
        shutil.rmtree(OUT_DIR)
    os.makedirs(OUT_DIR)

    write(os.path.join(OUT_DIR, "assets", "style.css"), CSS.strip())
    write(os.path.join(OUT_DIR, "assets", "app.js"), JS.strip())

    by_loc = OrderedDict()
    by_pin = defaultdict(list)
    for r in rows:
        by_loc.setdefault(r["locslug"], []).append(r)
        by_pin[r["pincode"]].append(r)
    loc_keys = sorted(by_loc.keys())
    pin_keys = sorted(by_pin.keys())

    # reserve hub paths so landing slugs cannot overwrite them
    reserved = set(loc_keys) | {"pincode-" + p for p in pin_keys} | {"assets"}
    clash = [r["slug"] for r in rows if r["slug"] in reserved]
    if clash:
        raise SystemExit(f"ERROR: landing slugs clash with hub paths: {clash[:5]}")

    urls = [SITE_URL + "/"]

    # landing pages
    for li, lk in enumerate(loc_keys):
        group = by_loc[lk]
        for i, r in enumerate(group):
            same = [group[(i + k) % len(group)] for k in range(1, 5)] if len(group) > 1 else []
            same = [x for x in same if x["slug"] != r["slug"]][:4]
            near = []
            for k in range(1, 5):
                ng = by_loc[loc_keys[(li + k) % len(loc_keys)]]
                if ng is group:
                    continue
                near.append(ng[i % len(ng)])
            write(os.path.join(OUT_DIR, r["slug"], "index.html"), landing_page(r, same, near))

    # locality hubs
    for lk in loc_keys:
        group = by_loc[lk]
        name = group[0]["locality"]
        url = f"{SITE_URL}/{lk}/"
        links = [(r["slug"], f'{r["service"]} near {r["landmark"]} ({inr(r["pmin"])}–{inr(r["pmax"])})') for r in group]
        pins = sorted({r["pincode"] for r in group})
        intro = (f"Browse {len(group)} PG, hostel and room listings in {esc(name)}, {esc(CITY_NAME)} "
                 f"(pincode {esc(', '.join(pins))}). Rent from {inr(min(r['pmin'] for r in group))} "
                 f"to {inr(max(r['pmax'] for r in group))} per month. Zero brokerage.")
        write(os.path.join(OUT_DIR, lk, "index.html"), hub_page(
            f"PG & Hostels in {name}, {CITY_NAME} – {len(group)} Listings",
            f"PG & Hostels in {name}, {CITY_NAME}",
            f"{len(group)} verified PG, hostel and room listings in {name}, {CITY_NAME}. Zero brokerage. Call {DISPLAY_PHONE}.",
            url, f'<a href="/">Home</a> › {esc(name)}', intro, links))
        urls.append(url)

    # pincode hubs
    for p in pin_keys:
        group = by_pin[p]
        url = f"{SITE_URL}/pincode-{p}/"
        links = [(r["slug"], f'{r["service"]} in {r["locality"]} near {r["landmark"]}') for r in group]
        locs = sorted({r["locality"] for r in group})
        intro = (f"{len(group)} PG &amp; hostel listings in pincode {esc(p)}, {esc(CITY_NAME)} "
                 f"covering {esc(', '.join(locs[:6]))}. Zero brokerage, direct owners.")
        write(os.path.join(OUT_DIR, f"pincode-{p}", "index.html"), hub_page(
            f"PG & Hostels in Pincode {p}, {CITY_NAME} – {len(group)} Listings",
            f"PG & Hostels in Pincode {p}, {CITY_NAME}",
            f"{len(group)} PG, hostel and room listings in pincode {p}, {CITY_NAME}. Call {DISPLAY_PHONE}.",
            url, f'<a href="/">Home</a> › Pincode {esc(p)}', intro, links))
        urls.append(url)

    urls.extend(f"{SITE_URL}/{r['slug']}/" for r in rows)

    # homepage
    cats = sorted({r["service"] for r in rows}) or DEFAULT_CATEGORIES
    write(os.path.join(OUT_DIR, "index.html"), home_page(
        [(lk, by_loc[lk][0]["locality"], len(by_loc[lk])) for lk in loc_keys],
        [(p, len(by_pin[p])) for p in pin_keys],
        cats[:12], rows))

    n = build_sitemaps(urls)
    write(os.path.join(OUT_DIR, "robots.txt"),
          f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    write(os.path.join(OUT_DIR, "404.html"),
          head("Page not found", "Page not found", SITE_URL + "/404.html")
          + top_bar() + '<main class="w"><h1>Page not found</h1><p><a href="/">Go to homepage</a></p></main>' + footer())

    print(f"Localities: {len(loc_keys)} | Pincodes: {len(pin_keys)} | Landing pages: {len(rows)}")
    print(f"Sitemap URLs: {len(urls)} in {n} files (sitemap-1.xml .. sitemap-{n}.xml)")
    print(f"Done -> {OUT_DIR}/")


if __name__ == "__main__":
    main()
