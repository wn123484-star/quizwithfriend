from datetime import timedelta

BRAND_NAME = "Tần Số"
BRAND_TAGLINE = "Chạm chung góc nhìn"

THEMES = [
    {"id": "sage", "name": "Rừng Mộc", "mode": "light", "mode_label": "Sáng", "colors": ["#F5F1E8", "#3A5E4E", "#9C5A3C"]},
    {"id": "sunset", "name": "Hoàng Hôn", "mode": "light", "mode_label": "Sáng", "colors": ["#FDF6F0", "#B8503A", "#D98A4E"]},
    {"id": "ocean", "name": "Biển Sương", "mode": "light", "mode_label": "Sáng", "colors": ["#F1F6FA", "#255E8A", "#4292AB"]},
    {"id": "matcha", "name": "Matcha Sữa", "mode": "light", "mode_label": "Sáng", "colors": ["#F4F7F0", "#4A7C59", "#C58940"]},
    {"id": "sakura", "name": "Hoa Anh Đào", "mode": "light", "mode_label": "Sáng", "colors": ["#FDF4F7", "#BE4B76", "#D97C9B"]},
    {"id": "paper", "name": "Cà Phê Giấy", "mode": "light", "mode_label": "Sáng", "colors": ["#F7F2EA", "#7A4E2D", "#B07D52"]},
    {"id": "forest", "name": "Rừng Đêm", "mode": "dark", "mode_label": "Tối", "colors": ["#151A18", "#7FB39B", "#DCA083"]},
    {"id": "lavender", "name": "Oải Hương", "mode": "dark", "mode_label": "Tối", "colors": ["#171522", "#A78BFA", "#7ED9B4"]},
    {"id": "midnight", "name": "Đêm Biển", "mode": "dark", "mode_label": "Tối", "colors": ["#0F172A", "#38BDF8", "#6EE7B7"]},
    {"id": "cyber", "name": "Cyber Neon", "mode": "dark", "mode_label": "Tối", "colors": ["#100F1C", "#22D3EE", "#F472B6"]},
    {"id": "graphite", "name": "Than Chì", "mode": "dark", "mode_label": "Tối", "colors": ["#141517", "#E4E4E7", "#A1A1AA"]},
    {"id": "amber", "name": "Đêm Hổ Phách", "mode": "dark", "mode_label": "Tối", "colors": ["#191410", "#F59E0B", "#FB923C"]},
]

THEME_MAP = {t["id"]: t for t in THEMES}

AVATAR_PRESETS = [
    {
        "id": "fox",
        "label": "Cáo Tinh Anh",
        "bg": "#FDE6D2",
        "fg": "#9A3412",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M13 14L26 24L15 32L13 14Z" fill="#EA580C"/><path d="M51 14L38 24L49 32L51 14Z" fill="#EA580C"/><path d="M16 18L23 24L17 28L16 18Z" fill="#FFF7ED"/><path d="M48 18L41 24L47 28L48 18Z" fill="#FFF7ED"/><ellipse cx="32" cy="36" rx="19" ry="16" fill="#F97316"/><path d="M15 36C18 46 26 52 32 52C38 52 46 46 49 36C44 38 38 35 32 42C26 35 20 38 15 36Z" fill="#FFFDF8"/><circle cx="24" cy="34" r="2.6" fill="#1C1917"/><circle cx="40" cy="34" r="2.6" fill="#1C1917"/><path d="M29 42L32 45L35 42H29Z" fill="#1C1917"/></svg>',
    },
    {
        "id": "rabbit",
        "label": "Thỏ Mộng Mơ",
        "bg": "#FCE7F3",
        "fg": "#9D174D",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><ellipse cx="23" cy="18" rx="5.5" ry="13" transform="rotate(-10 23 18)" fill="#FFFFFF" stroke="#F472B6" stroke-width="2"/><ellipse cx="41" cy="18" rx="5.5" ry="13" transform="rotate(10 41 18)" fill="#FFFFFF" stroke="#F472B6" stroke-width="2"/><ellipse cx="23" cy="19" rx="2.6" ry="8" transform="rotate(-10 23 19)" fill="#FBCFE8"/><ellipse cx="41" cy="19" rx="2.6" ry="8" transform="rotate(10 41 19)" fill="#FBCFE8"/><circle cx="32" cy="38" r="16" fill="#FFFFFF" stroke="#F472B6" stroke-width="2"/><circle cx="25" cy="36" r="2.5" fill="#1F2937"/><circle cx="39" cy="36" r="2.5" fill="#1F2937"/><ellipse cx="21" cy="40" rx="3" ry="1.8" fill="#F9A8D4"/><ellipse cx="43" cy="40" rx="3" ry="1.8" fill="#F9A8D4"/><path d="M29.5 41.5Q32 44 34.5 41.5" stroke="#EC4899" stroke-width="2" stroke-linecap="round"/></svg>',
    },
    {
        "id": "cat",
        "label": "Mèo Mướp",
        "bg": "#FEF3C7",
        "fg": "#92400E",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M16 15L27 23L16 31V15Z" fill="#F59E0B"/><path d="M48 15L37 23L48 31V15Z" fill="#F59E0B"/><path d="M19 19L24 23L19 27V19Z" fill="#FDE68A"/><path d="M45 19L40 23L45 27V19Z" fill="#FDE68A"/><circle cx="32" cy="37" r="16.5" fill="#FBBF24"/><path d="M29 21V26M32 20.5V26.5M35 21V26" stroke="#B45309" stroke-width="2" stroke-linecap="round"/><circle cx="25" cy="35" r="2.6" fill="#1C1917"/><circle cx="39" cy="35" r="2.6" fill="#1C1917"/><path d="M30 40L32 42L34 40H30Z" fill="#BE123C"/><path d="M13 38H20M13 42H20M44 38H51M44 42H51" stroke="#92400E" stroke-width="1.8" stroke-linecap="round"/></svg>',
    },
    {
        "id": "shiba",
        "label": "Cún Shiba",
        "bg": "#FFEDD5",
        "fg": "#9A3412",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M15 16L27 23L17 31L15 16Z" fill="#D97706"/><path d="M49 16L37 23L47 31L49 16Z" fill="#D97706"/><circle cx="32" cy="37" r="17" fill="#F59E0B"/><path d="M16 39C18 48 25 54 32 54C39 54 46 48 48 39C43 38 39 36 32 39C25 36 21 38 16 39Z" fill="#FFFBEB"/><ellipse cx="26" cy="31" rx="2.4" ry="1.4" fill="#FFFBEB"/><ellipse cx="38" cy="31" rx="2.4" ry="1.4" fill="#FFFBEB"/><circle cx="25" cy="36" r="2.5" fill="#1C1917"/><circle cx="39" cy="36" r="2.5" fill="#1C1917"/><ellipse cx="32" cy="41" rx="3" ry="2.2" fill="#1C1917"/><path d="M29 45Q32 47.5 35 45" stroke="#1C1917" stroke-width="2" stroke-linecap="round"/></svg>',
    },
    {
        "id": "panda",
        "label": "Gấu Trúc",
        "bg": "#DCFCE7",
        "fg": "#166534",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="19" cy="21" r="7" fill="#1F2937"/><circle cx="45" cy="21" r="7" fill="#1F2937"/><circle cx="32" cy="37" r="17" fill="#FFFFFF" stroke="#1F2937" stroke-width="2"/><ellipse cx="24" cy="36" rx="5.2" ry="6.2" transform="rotate(-14 24 36)" fill="#1F2937"/><ellipse cx="40" cy="36" rx="5.2" ry="6.2" transform="rotate(14 40 36)" fill="#1F2937"/><circle cx="24.5" cy="35" r="1.8" fill="#FFFFFF"/><circle cx="39.5" cy="35" r="1.8" fill="#FFFFFF"/><ellipse cx="32" cy="42" rx="3" ry="2" fill="#1F2937"/><path d="M29 46Q32 48.5 35 46" stroke="#1F2937" stroke-width="2" stroke-linecap="round"/></svg>',
    },
    {
        "id": "owl",
        "label": "Cú Mèo",
        "bg": "#EDE9FE",
        "fg": "#5B21B6",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M16 18L24 23L18 29L16 18Z" fill="#6D28D9"/><path d="M48 18L40 23L46 29L48 18Z" fill="#6D28D9"/><circle cx="32" cy="37" r="17" fill="#7C3AED"/><circle cx="24.5" cy="35" r="7" fill="#FAF5FF"/><circle cx="39.5" cy="35" r="7" fill="#FAF5FF"/><circle cx="24.5" cy="35" r="3.2" fill="#1E1B4B"/><circle cx="39.5" cy="35" r="3.2" fill="#1E1B4B"/><circle cx="25.5" cy="33.8" r="1" fill="#FFFFFF"/><circle cx="40.5" cy="33.8" r="1" fill="#FFFFFF"/><path d="M29 41L32 46L35 41H29Z" fill="#F59E0B"/></svg>',
    },
    {
        "id": "otter",
        "label": "Rái Cá",
        "bg": "#E0F2FE",
        "fg": "#075985",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="17" cy="28" r="5" fill="#92400E"/><circle cx="47" cy="28" r="5" fill="#92400E"/><ellipse cx="32" cy="37" rx="18" ry="15.5" fill="#B45309"/><ellipse cx="32" cy="40" rx="12" ry="9.5" fill="#FEF3C7"/><circle cx="24" cy="34" r="2.5" fill="#1C1917"/><circle cx="40" cy="34" r="2.5" fill="#1C1917"/><ellipse cx="32" cy="39" rx="3.4" ry="2.4" fill="#451A03"/><path d="M28.5 43.5Q32 46 35.5 43.5" stroke="#451A03" stroke-width="2" stroke-linecap="round"/></svg>',
    },
    {
        "id": "koala",
        "label": "Gấu Koala",
        "bg": "#E2E8F0",
        "fg": "#334155",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="15" cy="31" r="8.5" fill="#94A3B8"/><circle cx="49" cy="31" r="8.5" fill="#94A3B8"/><circle cx="15.5" cy="31.5" r="4.5" fill="#F1F5F9"/><circle cx="48.5" cy="31.5" r="4.5" fill="#F1F5F9"/><circle cx="32" cy="37" r="16" fill="#CBD5E1"/><circle cx="24.5" cy="35" r="2.5" fill="#0F172A"/><circle cx="39.5" cy="35" r="2.5" fill="#0F172A"/><ellipse cx="32" cy="39.5" rx="4" ry="5.5" fill="#334155"/><path d="M29.5 47Q32 49 34.5 47" stroke="#334155" stroke-width="1.8" stroke-linecap="round"/></svg>',
    },
]

AVATAR_MAP = {a["id"]: a for a in AVATAR_PRESETS}

LEGACY_AVATAR_ALIAS = {
    "sage": "fox",
    "sunset": "shiba",
    "ocean": "otter",
    "lavender": "owl",
    "sakura": "rabbit",
    "amber": "cat",
    "forest": "panda",
    "midnight": "koala",
}


def resolve_theme(theme_id):
    return THEME_MAP.get(theme_id, THEME_MAP["sage"])


def resolve_avatar(avatar_seed):
    key = LEGACY_AVATAR_ALIAS.get(avatar_seed, avatar_seed)
    return AVATAR_MAP.get(key, AVATAR_MAP["fox"])


def to_vn_time(dt):
    if dt is None:
        return None
    return dt + timedelta(hours=7)


def format_vn_time(dt, fmt="%H:%M · %d/%m/%Y"):
    vn = to_vn_time(dt)
    return vn.strftime(fmt) if vn else ""
