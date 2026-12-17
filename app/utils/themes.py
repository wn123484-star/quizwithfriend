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
    {"id": "sage", "label": "Xanh Mộc", "bg": "#3A5E4E", "fg": "#FFFDF8"},
    {"id": "sunset", "label": "Cam Hoàng Hôn", "bg": "#B8503A", "fg": "#FFFDFB"},
    {"id": "ocean", "label": "Xanh Đại Dương", "bg": "#255E8A", "fg": "#FFFFFF"},
    {"id": "lavender", "label": "Tím Oải Hương", "bg": "#7C3AED", "fg": "#FFFFFF"},
    {"id": "sakura", "label": "Hồng Anh Đào", "bg": "#BE4B76", "fg": "#FFFFFF"},
    {"id": "amber", "label": "Vàng Hổ Phách", "bg": "#D97706", "fg": "#FFFFFF"},
    {"id": "forest", "label": "Rừng Sâu", "bg": "#1F4E3D", "fg": "#E9F0EC"},
    {"id": "midnight", "label": "Xanh Đêm", "bg": "#0284C7", "fg": "#FFFFFF"},
]

AVATAR_MAP = {a["id"]: a for a in AVATAR_PRESETS}


def resolve_theme(theme_id):
    return THEME_MAP.get(theme_id, THEME_MAP["sage"])


def resolve_avatar(avatar_seed):
    return AVATAR_MAP.get(avatar_seed, AVATAR_MAP["sage"])
