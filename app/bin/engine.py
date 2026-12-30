#!/usr/bin/env python3
"""The engine of Twitch (for astraOS): asked and answered in lines of JSON over a pipe.

{"id": 1, "do": "live", "c": "…"} comes in, {"id": 1, "is": …} or {"id": 1, "wrong": "…"} goes out; what happens by
itself (the chat, the sign-in) comes as {"on": "chat", "is": …}. Without an account it asks for what www.twitch.tv shows
to every visitor. With one (only when api.json holds the number that Twitch gave to this app) it uses the official
interface, Helix. Only the standard library of Python is needed.
"""
import json, os, random, re, socket, ssl, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = "kimne78kx3ncx6brgo4mv6wki5h1ko"      # the number of the site itself, which it tells every visitor
AGENT = "twitch-for-astraos/1.0"
SCOPES = "user:read:follows user:read:chat user:write:chat chat:read"
try: OWN = json.load(open(os.path.join(HERE, "api.json"))).get("client_id") or ""
except (OSError, ValueError, AttributeError): OWN = ""
lock = threading.Lock()


def tell(o):
    with lock:
        sys.stdout.write(json.dumps(o, ensure_ascii=False) + "\n"); sys.stdout.flush()


def web(u, data=None, head=None, wait=15, method=None):
    r = urllib.request.Request(u, data if data is None or isinstance(data, bytes) else json.dumps(data).encode(), {"User-Agent": AGENT, **({"Content-Type": "application/json"} if data is not None else {}), **(head or {})}, method=method)
    with urllib.request.urlopen(r, timeout=wait) as a: return a.read()


def gql(q, /, **v):
    r = json.loads(web("https://gql.twitch.tv/gql", {"query": q, "variables": v}, {"Client-Id": SITE}))
    if r.get("errors") and not any((r.get("data") or {}).values()): raise ValueError(r["errors"][0].get("message") or "Twitch does not answer")
    return r.get("data") or {}


def nodes(x): return [e["node"] for e in (x or {}).get("edges") or [] if e and e.get("node")]


# ---- What one sees without an account
STREAM = "id title viewersCount createdAt previewImageURL(width:640,height:360) game{id name displayName} freeformTags{name} broadcaster{id login displayName profileImageURL(width:70) roles{isPartner}}"


def stream(n, who=None):
    b = who or n.get("broadcaster") or {}; g = n.get("game") or {}
    return {"kind": "live", "id": b.get("login") or "", "num": b.get("id"), "title": n.get("title") or "", "who": b.get("displayName") or "", "face": b.get("profileImageURL") or "", "pic": (n.get("previewImageURL") or "") + f"?{int(time.time() // 120)}", "eyes": n.get("viewersCount") or 0, "game": g.get("displayName") or "", "gameId": g.get("name") or "", "at": stamp(n.get("createdAt")), "tags": [t["name"] for t in n.get("freeformTags") or []][:3], "sure": bool((b.get("roles") or {}).get("isPartner"))}


def stamp(s):
    if not s: return None
    import calendar
    return calendar.timegm(time.strptime(s[:19], "%Y-%m-%dT%H:%M:%S"))


def game(g): return {"kind": "game", "id": g.get("name") or "", "title": g.get("displayName") or "", "pic": (g.get("boxArtURL") or "").replace("{width}", "285").replace("{height}", "380"), "eyes": g.get("viewersCount") or 0, "tags": [t.get("localizedName") or "" for t in g.get("tags") or []][:2]}


def home(lang=""):
    """The most seen, and beside them those in the language of the person (Twitch gives thirty at a time)."""
    near = lang.upper() if re.fullmatch("[a-zA-Z]{2}", lang or "") else ""; part = f"{{edges{{node{{{STREAM}}}}}}}"
    d = gql(f"{{streams(first:30){part} {f'near:streams(first:30,options:{{languages:[{near}]}}){part}' if near else ''} games(first:24){{edges{{node{{name displayName viewersCount boxArtURL(width:285,height:380)}}}}}}}}")
    return {"list": [stream(n) for n in nodes(d.get("streams"))], "near": [stream(n) for n in nodes(d.get("near"))], "games": [game(g) for g in nodes(d.get("games"))]}


def games(): return [game(g) for g in nodes(gql("{games(first:100){edges{node{name displayName viewersCount boxArtURL(width:285,height:380)}}}}").get("games"))]


def of(g, lang=""):
    o = f",options:{{languages:[{lang.upper()}]}}" if re.fullmatch("[a-zA-Z]{2}", lang or "") else ""
    d = gql(f"query($n:String!){{game(name:$n){{name displayName viewersCount followersCount boxArtURL(width:285,height:380) streams(first:100{o}){{edges{{node{{{STREAM}}}}}}}}}}}", n=g).get("game")
    if not d: raise ValueError("There is nothing here")
    return {**game(d), "fans": d.get("followersCount"), "list": [stream(n) for n in nodes(d.get("streams"))]}


def many(l):
    """Those one follows: who is on just now."""
    o = []
    for i in range(0, len(l), 90):
        for u in gql(f"query($l:[String!]!){{users(logins:$l){{id login displayName profileImageURL(width:70) roles{{isPartner}} stream{{{STREAM}}} lastBroadcast{{startedAt}}}}}}", l=l[i:i + 90]).get("users") or []:
            if u: o.append(stream(u["stream"], u) if u.get("stream") else {"kind": "channel", "id": u["login"], "num": u["id"], "who": u["displayName"], "face": u["profileImageURL"], "last": stamp((u.get("lastBroadcast") or {}).get("startedAt"))})
    return o


def channel(c):
    u = gql(f"query($l:String!){{user(login:$l){{id login displayName description createdAt profileImageURL(width:300) bannerImageURL primaryColorHex roles{{isPartner}} followers{{totalCount}} lastBroadcast{{startedAt title game{{displayName}}}} stream{{{STREAM}}} channel{{socialMedias{{name title url}}}}}}}}", l=c).get("user")
    if not u: raise ValueError("There is no such channel")
    return {"id": u["login"], "num": u["id"], "who": u["displayName"], "face": u["profileImageURL"], "wide": u.get("bannerImageURL") or "", "about": u.get("description") or "", "color": u.get("primaryColorHex") or "", "sure": bool((u.get("roles") or {}).get("isPartner")), "fans": (u.get("followers") or {}).get("totalCount") or 0, "last": stamp((u.get("lastBroadcast") or {}).get("startedAt")), "live": stream(u["stream"], u) if u.get("stream") else None, "links": [{"name": s.get("title") or s.get("name"), "url": s["url"]} for s in (u.get("channel") or {}).get("socialMedias") or [] if s.get("url", "").startswith("https://")]}


def vods(c, kind="ARCHIVE"):
    d = gql("query($l:String!,$t:BroadcastType){user(login:$l){login displayName profileImageURL(width:70) videos(first:60,type:$t,sort:TIME){edges{node{id title lengthSeconds publishedAt viewCount previewThumbnailURL(width:640,height:360) game{displayName}}}}}}", l=c, t=kind).get("user") or {}
    return [{"kind": "vod", "id": n["id"], "title": n["title"] or "", "who": d["displayName"], "login": d["login"], "face": d["profileImageURL"], "pic": n["previewThumbnailURL"], "long": n["lengthSeconds"], "eyes": n["viewCount"], "at": stamp(n["publishedAt"]), "game": (n.get("game") or {}).get("displayName") or ""} for n in nodes(d.get("videos"))]


def clips(c, span="LAST_WEEK"):
    d = gql("query($l:String!,$p:ClipsPeriod){user(login:$l){login displayName profileImageURL(width:70) clips(first:60,criteria:{period:$p,sort:VIEWS_DESC}){edges{node{slug title durationSeconds createdAt viewCount thumbnailURL(width:480,height:272) curator{displayName} game{displayName}}}}}}", l=c, p=span).get("user") or {}
    return [{"kind": "clip", "id": n["slug"], "title": n["title"] or "", "who": d["displayName"], "login": d["login"], "face": d["profileImageURL"], "pic": n["thumbnailURL"], "long": n["durationSeconds"], "eyes": n["viewCount"], "at": stamp(n["createdAt"]), "by": (n.get("curator") or {}).get("displayName") or "", "game": (n.get("game") or {}).get("displayName") or ""} for n in nodes(d.get("clips"))]


def find(q):
    d = gql("query($q:String!){searchSuggestions(queryFragment:$q,requestID:\"1\"){edges{node{text content{__typename ... on SearchSuggestionChannel{id login profileImageURL(width:150) isLive isVerified user{displayName description followers{totalCount}}} ... on SearchSuggestionCategory{id boxArtURL(width:285,height:380) game{name displayName viewersCount}}}}}} user(login:$l){id login displayName description profileImageURL(width:150) followers{totalCount} stream{id}} searchCategories(query:$q,first:12){edges{node{name displayName viewersCount boxArtURL(width:285,height:380)}}}}".replace("$q:String!", "$q:String!,$l:String!"), q=q, l=re.sub(r"\W", "", q).lower()[:25] or "a")
    who, what, words = [], [], []
    for n in nodes(d.get("searchSuggestions")):
        c = n.get("content") or {}; words.append(n["text"])
        if c.get("__typename") == "SearchSuggestionChannel": who.append({"kind": "channel", "id": c["login"], "num": c["id"], "who": (c.get("user") or {}).get("displayName") or n["text"], "face": c["profileImageURL"], "on": bool(c.get("isLive")), "about": (c.get("user") or {}).get("description") or "", "fans": ((c.get("user") or {}).get("followers") or {}).get("totalCount") or 0})
        elif c.get("game"): what.append(game({**c["game"], "boxArtURL": c.get("boxArtURL")}))
    u = d.get("user")
    if u and all(w["id"] != u["login"] for w in who): who.insert(0, {"kind": "channel", "id": u["login"], "num": u["id"], "who": u["displayName"], "face": u["profileImageURL"], "on": bool(u.get("stream")), "about": u.get("description") or "", "fans": (u.get("followers") or {}).get("totalCount") or 0})
    for g in nodes(d.get("searchCategories")):
        if all(w["id"] != g["name"] for w in what): what.append(game(g))
    if signed():
        for c in helix("search/channels", query=q, first=20).get("data") or []:
            if all(w["id"] != c["broadcaster_login"] for w in who): who.append({"kind": "channel", "id": c["broadcaster_login"], "num": c["id"], "who": c["display_name"], "face": c["thumbnail_url"], "on": c["is_live"], "about": c.get("title") or "", "fans": 0})
    return {"who": who, "what": what, "words": list(dict.fromkeys(words))[:8]}


# ---- Playing
def ways(m3u):
    o, x, names = [], None, {}
    for l in m3u.splitlines():
        if l.startswith("#EXT-X-MEDIA:"):
            g = re.search(r'GROUP-ID="([^"]+)"', l); n = re.search(r'NAME="([^"]+)"', l)
            if g and n: names[g[1]] = n[1]
        elif l.startswith("#EXT-X-STREAM-INF:"): x = l
        elif l and not l.startswith("#") and x:
            r = re.search(r"RESOLUTION=\d+x(\d+)", x); f = re.search(r"FRAME-RATE=([\d.]+)", x); v = re.search(r'VIDEO="([^"]+)"', x); b = re.search(r"BANDWIDTH=(\d+)", x)
            o.append({"name": names.get(v[1] if v else "", ""), "high": int(r[1]) if r else 0, "fps": round(float(f[1])) if f else 0, "bits": int(b[1]) if b else 0, "url": l}); x = None
    return sorted(o, key=lambda w: (-w["high"], -w["fps"], -w["bits"]))


def hls(kind, i, t):
    q = {"allow_source": "true", "allow_audio_only": "true", "p": random.randrange(10**7), "player": "twitchweb", "playlist_include_framerate": "true", "supported_codecs": "h264", "sig": t["signature"], "token": t["value"]}
    try: return ways(web(f"https://usher.ttvnw.net/{kind}/{urllib.parse.quote(i)}.m3u8?" + urllib.parse.urlencode(q)).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code == 404: raise ValueError("The channel is not on just now" if kind != "vod" else "This recording is gone")
        if e.code == 403: raise ValueError("Only those who support the channel may see this")
        raise


WAY = 'params:{platform:"web",playerBackend:"mediaplayer",playerType:"site"}'


def live(c): return {"ways": hls("api/channel/hls", c, gql(f"query($l:String!){{streamPlaybackAccessToken(channelName:$l,{WAY}){{value signature}}}}", l=c).get("streamPlaybackAccessToken") or refuse())}


def refuse(): raise ValueError("The channel is not on just now")


def vod(i):
    d = gql(f"query($i:ID!){{videoPlaybackAccessToken(id:$i,{WAY}){{value signature}} video(id:$i){{title moments(first:60,momentRequestType:VIDEO_CHAPTER_MARKERS){{edges{{node{{description positionMilliseconds}}}}}}}}}}", i=i)
    if not d.get("videoPlaybackAccessToken"): raise ValueError("This recording is gone")
    return {"ways": hls("vod", i, d["videoPlaybackAccessToken"]), "parts": [{"at": n["positionMilliseconds"] / 1000, "title": n["description"]} for n in nodes((d.get("video") or {}).get("moments"))]}


def clip(i):
    c = gql(f"query($s:ID!){{clip(slug:$s){{playbackAccessToken({WAY}){{value signature}} videoQualities{{quality sourceURL frameRate}}}}}}", s=i).get("clip")
    if not c: raise ValueError("This clip is gone")
    t = c["playbackAccessToken"]; q = urllib.parse.urlencode({"sig": t["signature"], "token": t["value"]})
    return {"ways": sorted(({"name": v["quality"] + "p", "high": int(v["quality"]), "fps": round(v.get("frameRate") or 30), "bits": 0, "url": v["sourceURL"] + "?" + q} for v in c["videoQualities"]), key=lambda w: -w["high"])}


# ---- The chat: the door that Twitch keeps open for programs (IRC). Reading needs no account.
WIDE = "'22=GG\\H377?I2=27G9FFHEFCFF23III@[JHMLEDNN1CICWNOGOHGHNJ\\JJG777=<4CFCFD7FD00B0VDEFF8A5DCRBCB;5;I"
COLORS = ["#ff4a4a", "#5c8dff", "#3cc46a", "#ff7f50", "#9acd32", "#ff6b35", "#2ebf91", "#daa520", "#e0709e", "#6fb1ff", "#1fb8c4", "#a970ff"]


def wide(s, z=13.5, bold=False): return sum((ord(WIDE[ord(c) - 32]) - 33) / 60 if 32 <= ord(c) < 127 else 1.0 if ord(c) > 0x2e80 else 0.0 if 0x300 <= ord(c) < 0x370 or 0xfe00 <= ord(c) < 0xfe10 or c == "\u200d" else 0.62 for c in s) * z * (1.07 if bold else 1.015)


def readable(c, who):
    """The colour of a name, light enough for a dark ground and dark enough for a light one."""
    if not re.fullmatch("#[0-9a-fA-F]{6}", c or ""): c = COLORS[sum(map(ord, who)) % len(COLORS)]
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5)); l = (0.3 * r + 0.59 * g + 0.11 * b)
    if l < 95: k = (95 - l) / 200 + 0.12; r, g, b = (round(x + (255 - x) * k) for x in (r, g, b))
    elif l > 200: r, g, b = (round(x * 0.78) for x in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


class Chat:
    def __init__(self): self.s = None; self.to = ""; self.n = 0; self.line = []; self.marks = {}; self.base = None; self.room = ""; self.own = {}

    def join(self, c, num=""):
        self.leave(); self.to = c; self.n += 1; self.room = num; threading.Thread(target=self.run, args=(self.n, c, num), daemon=True).start()

    def leave(self):
        self.to = ""; self.n += 1; s, self.s = self.s, None
        if s:
            try: s.close()
            except OSError: pass

    def pictures(self, c):
        """The small marks before the names, and the pictures that viewers of this channel have from 7TV and BetterTTV."""
        try:
            if self.base is None: self.base = {f"{b['setID']}/{b['version']}": [b["imageURL"], b["title"]] for b in gql("{badges{setID version title imageURL(size:DOUBLE)}}").get("badges") or []}
            u = gql("query($l:String!){user(login:$l){id broadcastBadges{setID version title imageURL(size:DOUBLE)}}}", l=c).get("user") or {}
            self.marks = {**self.base, **{f"{b['setID']}/{b['version']}": [b["imageURL"], b["title"]] for b in u.get("broadcastBadges") or []}}
        except Exception: pass
        own = {}
        def seven(p):
            d = json.loads(web(f"https://7tv.io/v3/{p}", wait=8)); return {e["name"]: f"https://cdn.7tv.app/emote/{e['id']}/2x.webp" for e in ((d.get("emote_set") or d).get("emotes") or [])}
        def better(p):
            d = json.loads(web(f"https://api.betterttv.net/3/cached/{p}", wait=8)); l = d if isinstance(d, list) else (d.get("channelEmotes") or []) + (d.get("sharedEmotes") or []); return {e["code"]: f"https://cdn.betterttv.net/emote/{e['id']}/2x.webp" for e in l}
        for f, p in ((better, "emotes/global"), (seven, "emote-sets/global"), (better, f"users/twitch/{self.room}"), (seven, f"users/twitch/{self.room}")):
            try: own.update(f(p))
            except Exception: pass
        self.own = own

    def run(self, n, c, num):
        threading.Thread(target=self.pictures, args=(c,), daemon=True).start(); threading.Thread(target=self.flush, args=(n,), daemon=True).start(); fall = 0
        while self.n == n:
            try:
                s = ssl.create_default_context().wrap_socket(socket.create_connection(("irc.chat.twitch.tv", 6697), 15), server_hostname="irc.chat.twitch.tv"); s.settimeout(400); self.s = s
                s.sendall(f"CAP REQ :twitch.tv/tags twitch.tv/commands\r\nNICK justinfan{random.randrange(10000, 99999)}\r\nJOIN #{c}\r\n".encode()); b = b""; fall = 0
                while self.n == n:
                    r = s.recv(65536)
                    if not r: break
                    *l, b = (b + r).split(b"\r\n")
                    for x in l: self.hear(x.decode("utf-8", "replace"), s)
            except (OSError, ssl.SSLError): pass
            if self.n != n: return
            fall += 1; time.sleep(min(30, 2 ** fall))

    def flush(self, n):
        while self.n == n:
            time.sleep(0.3)
            if self.line and self.n == n:
                l, self.line = self.line, []; tell({"on": "chat", "is": l[-40:]})

    def hear(self, x, s=None):
        if x.startswith("PING"):
            if s: s.sendall(b"PONG :tmi.twitch.tv\r\n")
            return
        tags = {}
        if x.startswith("@"):
            t, _, x = x[1:].partition(" ")
            for p in t.split(";"): k, _, v = p.partition("="); tags[k] = v.replace("\\s", " ").replace("\\:", ";").replace("\\\\", "\\")
        m = re.match(r":(\S+) (\S+)(?: (#\S+))?(?: :(.*))?$", x, re.S)
        if not m: return
        nick, what, words = m[1].split("!")[0], m[2], m[4] or ""
        if what == "PRIVMSG": self.line.append(self.said(tags, nick, words))
        elif what == "USERNOTICE":
            self.line.append({"id": tags.get("id") or str(time.time()), "sys": tags.get("system-msg") or "", "gift": True})
            if words: self.line.append(self.said({**tags, "id": (tags.get("id") or "") + "w"}, tags.get("login") or nick, words))
        elif what == "NOTICE" and words: self.line.append({"id": str(time.time()), "sys": words})
        elif what == "ROOMSTATE": tell({"on": "room", "is": {k: tags[k] for k in ("slow", "followers-only", "subs-only", "emote-only") if k in tags}})
        elif what == "CLEARCHAT": self.line = [l for l in self.line if words and l.get("login") != words]; tell({"on": "wipe", "is": {"who": words}})
        elif what == "CLEARMSG": self.line = [l for l in self.line if l["id"] != tags.get("target-msg-id")]; tell({"on": "wipe", "is": {"id": tags.get("target-msg-id")}})

    def said(self, tags, nick, words):
        me = words.startswith("\x01ACTION "); words = words[8:].rstrip("\x01") if me else words; who = tags.get("display-name") or nick; col = readable(tags.get("color"), nick)
        spots = {}
        for e in (tags.get("emotes") or "").split("/"):
            i, _, at = e.partition(":")
            for r in at.split(","):
                a, _, b = r.partition("-")
                if a.isdigit() and b.isdigit() and re.fullmatch(r"[\w-]+", i): spots[int(a)] = (int(b) + 1, f"https://static-cdn.jtvnw.net/emoticons/v2/{i}/default/dark/2.0")
        bits, at, run = [], 0, ""
        while at < len(words):
            if at in spots: bits += [["t", run]] if run else []; run = ""; bits.append(["e", spots[at][1], words[at:spots[at][0]]]); at = spots[at][0]
            else: run += words[at]; at += 1
        if run: bits.append(["t", run])
        marks = [self.marks[b] for b in (tags.get("badges") or "").split(",") if b in self.marks][:4]
        return {"id": tags.get("id") or str(time.time()), "login": nick, "who": who, "color": col, "lines": self.wrap(marks, who + ("" if me else ":"), bits, col, me), "text": words, "answer": tags.get("reply-parent-display-name") or "", "first": tags.get("first-msg") == "1", "cheer": int(tags["bits"]) if (tags.get("bits") or "").isdigit() else 0}

    def wrap(self, marks, name, bits, col, me, w=292.0):
        """The chat in lines that fit: words, marks and small pictures beside each other."""
        out, line, x = [], [], 0.0
        def new():
            nonlocal line, x
            out.append(line); line, x = [], 0.0
        def put(b, n):
            nonlocal x
            line.append(b); x += n
        for m in marks: put(["b", m[0], m[1]], 22)
        put(["n", name, col], wide(name, bold=True) + 5)
        for b in bits:
            if b[0] == "e":
                if x + 30 > w: new()
                put(["e", b[1], b[2]], 30); continue
            for k in re.findall(r"\s*\S+", b[1]):
                q = k.strip(); gap = " " if x and k != q or x and line and line[-1][0] != "t" else ""
                if q in self.own:
                    if x + 30 > w: new()
                    put(["e", self.own[q], q], 30); continue
                n = wide(gap + q)
                if x + n > w:
                    if x > 0: new(); gap = ""; n = wide(q)
                    while n > w:          # one word that is longer than the chat is wide
                        i = max(1, int(len(q) * w / n)); put(["t", q[:i]], w); new(); q = q[i:]; n = wide(q)
                if line and line[-1][0] == "t": line[-1] = ["t", line[-1][1] + gap + q]; x += n
                else: put(["t", (gap if line and line[-1][0] == "t" else "") + q], n + (4 if line else 0))
        if line: out.append(line)
        return [[[*p, me] if p[0] == "t" else p for p in l] for l in out[:14]]


chat = Chat()


# ---- With an account: the official interface
class Key: at = ""; again = ""; until = 0.0; me = None; asking = 0
key, klock = Key(), threading.Lock()


def signed(): return bool(OWN and key.at)


def oauth(p, **f): return json.loads(web("https://id.twitch.tv/oauth2/" + p, urllib.parse.urlencode({"client_id": OWN, **f}).encode(), {"Content-Type": "application/x-www-form-urlencoded"}))


def keep(r):
    key.at, key.again, key.until = r["access_token"], r.get("refresh_token") or key.again, time.time() + (r.get("expires_in") or 3600) - 120
    tell({"on": "key", "is": {"at": key.at, "again": key.again, "until": key.until}})


def renew():
    with klock:
        if key.until > time.time(): return
        try: keep(oauth("token", grant_type="refresh_token", refresh_token=key.again))
        except urllib.error.HTTPError as e:
            if e.code in (400, 401): key.at = ""; key.me = None; tell({"on": "out", "is": None}); raise ValueError("Sign in again: Twitch has ended the sign-in")
            raise


def helix(p, data=None, **q):
    if key.until < time.time(): renew()
    for last in (False, True):
        try: r = web(f"https://api.twitch.tv/helix/{p}?" + urllib.parse.urlencode(q), data, {"Client-Id": OWN, "Authorization": "Bearer " + key.at}); return json.loads(r) if r else {}
        except urllib.error.HTTPError as e:
            if e.code == 401 and not last: key.until = 0; renew(); continue
            try: s = json.loads(e.read()).get("message")
            except ValueError: s = None
            raise ValueError(s or str(e))


def me():
    u = helix("users")["data"][0]; key.me = u["id"]; return {"id": u["login"], "num": u["id"], "who": u["display_name"], "face": u["profile_image_url"]}


def use(at, again, until): key.at, key.again, key.until = at, again, until; return me()


def enter():
    if not OWN: raise ValueError("This edition of the app has no number from Twitch yet, so there is no sign-in")
    key.asking += 1; n = key.asking; r = oauth("device", scopes=SCOPES)
    def wait():
        end = time.time() + r.get("expires_in", 1800); every = max(2, r.get("interval", 5))
        while key.asking == n and time.time() < end:
            time.sleep(every)
            try: keep(oauth("token", scopes=SCOPES, device_code=r["device_code"], grant_type="urn:ietf:params:oauth:grant-type:device_code")); tell({"on": "in", "is": me()}); return
            except urllib.error.HTTPError as e:
                s = e.read().decode("utf-8", "replace")
                if "pending" not in s and "slow" not in s: tell({"on": "refused", "is": "Twitch has not accepted the sign-in"}); return
            except OSError: pass
        if key.asking == n: tell({"on": "refused", "is": "The code has run out"})
    threading.Thread(target=wait, daemon=True).start(); return {"code": r["user_code"], "url": r["verification_uri"]}


def leave():
    key.asking += 1; t, key.at, key.again, key.me = key.at, "", "", None
    try: web("https://id.twitch.tv/oauth2/revoke", urllib.parse.urlencode({"client_id": OWN, "token": t}).encode(), {"Content-Type": "application/x-www-form-urlencoded"})
    except OSError: pass


def follows():
    l, a = [], None
    while True:
        r = helix("channels/followed", user_id=key.me, first=100, **({"after": a} if a else {})); l += [c["broadcaster_login"] for c in r["data"]]; a = (r.get("pagination") or {}).get("cursor")
        if not a or len(l) > 1500: return l


def say(to, words, answer=""):
    r = helix("chat/messages", {"broadcaster_id": to, "sender_id": key.me, "message": words[:500], **({"reply_parent_message_id": answer} if answer else {})})["data"][0]
    if not r.get("is_sent"): raise ValueError((r.get("drop_reason") or {}).get("message") or "Twitch has not sent it")


DO = {"home": lambda q: home(q.get("lang") or ""), "games": lambda q: games(), "game": lambda q: of(q["g"], q.get("lang") or ""), "many": lambda q: many(q["l"]), "channel": lambda q: channel(q["c"]), "vods": lambda q: vods(q["c"], q.get("k") or "ARCHIVE"), "clips": lambda q: clips(q["c"], q.get("p") or "LAST_WEEK"), "find": lambda q: find(q["q"]), "live": lambda q: live(q["c"]), "vod": lambda q: vod(q["i"]), "clip": lambda q: clip(q["i"]),
      "join": lambda q: chat.join(q["c"], str(q.get("n") or "")), "part": lambda q: chat.leave(), "can": lambda q: bool(OWN), "enter": lambda q: enter(), "stopEnter": lambda q: setattr(key, "asking", key.asking + 1), "use": lambda q: use(q["at"], q["again"], q["until"]), "leave": lambda q: leave(), "follows": lambda q: follows(), "say": lambda q: say(q["to"], q["s"], q.get("answer") or "")}


def answer(q):
    try: tell({"id": q.get("id"), "is": DO[q["do"]](q)})
    except urllib.error.HTTPError as e: tell({"id": q.get("id"), "wrong": f"Twitch says {e.code}"})
    except Exception as e: tell({"id": q.get("id"), "wrong": str(e) or type(e).__name__})


if __name__ == "__main__":
    with ThreadPoolExecutor(8) as p:
        for l in sys.stdin:
            try: q = json.loads(l)
            except ValueError: continue
            p.submit(answer, q)
        chat.leave(); p.shutdown(wait=False, cancel_futures=True); os._exit(0)
