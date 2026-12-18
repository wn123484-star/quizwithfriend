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
        "label": "Cáo Cam",
        "bg": "#FFE4C7",
        "fg": "#9A3412",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#FFE4C7"/><ellipse cx="32" cy="61" rx="20" ry="11" fill="#F97316"/><ellipse cx="32" cy="61" rx="11" ry="7" fill="#FFFDF8"/><path d="M8 7L27 20L12 34L8 7Z" fill="#EA580C"/><path d="M56 7L37 20L52 34L56 7Z" fill="#EA580C"/><path d="M12.5 13L23.5 21L14.5 29.5L12.5 13Z" fill="#FFF3E0"/><path d="M51.5 13L40.5 21L49.5 29.5L51.5 13Z" fill="#FFF3E0"/><ellipse cx="32" cy="37" rx="25" ry="20.5" fill="#FB923C"/><path d="M8.5 39C12 51.5 22 57.5 32 57.5C42 57.5 52 51.5 55.5 39C49 41.5 41 37 32 45C23 37 15 41.5 8.5 39Z" fill="#FFFDF8"/><circle cx="21.5" cy="35.5" r="4.6" fill="#291A14"/><circle cx="42.5" cy="35.5" r="4.6" fill="#291A14"/><circle cx="23.1" cy="33.8" r="1.7" fill="#FFFFFF"/><circle cx="44.1" cy="33.8" r="1.7" fill="#FFFFFF"/><circle cx="20.1" cy="37.2" r="0.9" fill="#FFFFFF"/><circle cx="41.1" cy="37.2" r="0.9" fill="#FFFFFF"/><ellipse cx="14.5" cy="42.5" rx="4.5" ry="2.6" fill="#FDA4AF" fill-opacity="0.82"/><ellipse cx="49.5" cy="42.5" rx="4.5" ry="2.6" fill="#FDA4AF" fill-opacity="0.82"/><path d="M29 43.2C29 42.3 35 42.3 35 43.2L32 46.6L29 43.2Z" fill="#291A14"/><path d="M27.5 48.2Q30 51 32 48.6Q34 51 36.5 48.2" stroke="#291A14" stroke-width="2" stroke-linecap="round"/></svg>',
    },
    {
        "id": "white_fox",
        "label": "Cáo Bạch Tuyết",
        "bg": "#FFE4EC",
        "fg": "#BE123C",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#FFE4EC"/><ellipse cx="32" cy="61" rx="20" ry="10" fill="#FFFFFF"/><path d="M7 8L27 20L12 35L7 8Z" fill="#DC2626"/><path d="M57 8L37 20L52 35L57 8Z" fill="#DC2626"/><path d="M11 11L25 21L13.5 32L11 11Z" fill="#FFFFFF"/><path d="M53 11L39 21L50.5 32L53 11Z" fill="#FFFFFF"/><path d="M12.5 18L21 24L14.5 30.5L12.5 18Z" fill="#F9A8D4"/><path d="M51.5 18L43 24L49.5 30.5L51.5 18Z" fill="#F9A8D4"/><ellipse cx="32" cy="38" rx="24.5" ry="19.5" fill="#FFFFFF"/><rect x="21.5" y="17.5" width="21" height="7.5" rx="3.75" fill="#F9A8D4"/><path d="M25.5 17.5C26.5 21.5 27.5 23 28.5 25M31.5 17.5C32.5 21.5 33.5 23 34.5 25M37.5 17.5C38.5 21.5 39.5 23 40.5 25" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round"/><ellipse cx="21.8" cy="37" rx="5.6" ry="5" fill="#6D3B22"/><ellipse cx="42.2" cy="37" rx="5.6" ry="5" fill="#6D3B22"/><path d="M15.8 33.8Q21.8 30.5 27.8 34.2" stroke="#EC4899" stroke-width="2" stroke-linecap="round"/><path d="M36.2 34.2Q42.2 30.5 48.2 33.8" stroke="#EC4899" stroke-width="2" stroke-linecap="round"/><path d="M21.8 34.5C21.8 33.5 20.4 33.5 20.4 34.5C20.4 35.4 21.8 36.4 21.8 36.4C21.8 36.4 23.2 35.4 23.2 34.5C23.2 33.5 21.8 33.5 21.8 34.5Z" fill="#FFFFFF"/><path d="M42.2 34.5C42.2 33.5 40.8 33.5 40.8 34.5C40.8 35.4 42.2 36.4 42.2 36.4C42.2 36.4 43.6 35.4 43.6 34.5C43.6 33.5 42.2 33.5 42.2 34.5Z" fill="#FFFFFF"/><ellipse cx="16" cy="43.5" rx="3.8" ry="2" fill="#FDA4AF"/><ellipse cx="48" cy="43.5" rx="3.8" ry="2" fill="#FDA4AF"/><path d="M30.4 42.2L32 44L33.6 42.2H30.4Z" fill="#E11D48"/><path d="M28.5 46.5Q30.5 48.5 32 46.5Q33.5 48.5 35.5 46.5" stroke="#9F1239" stroke-width="1.8" stroke-linecap="round"/><path d="M21 55.5L32 58.2L43 55.5" stroke="#DC2626" stroke-width="3.2" stroke-linecap="round"/><path d="M27.5 55L32 58L27.5 61.2Z" fill="#EF4444"/><path d="M36.5 55L32 58L36.5 61.2Z" fill="#EF4444"/><circle cx="32" cy="58" r="2.2" fill="#B91C1C"/></svg>',
    },
    {
        "id": "black_cat",
        "label": "Mèo Đen",
        "bg": "#E2E8F0",
        "fg": "#1E293B",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#E2E8F0"/><ellipse cx="32" cy="61" rx="20" ry="10" fill="#18181B"/><path d="M10 9L27 20L12 34L10 9Z" fill="#18181B"/><path d="M54 9L37 20L52 34L54 9Z" fill="#18181B"/><path d="M14 14.5L23.5 21L15 28.5L14 14.5Z" fill="#475569"/><path d="M50 14.5L40.5 21L49 28.5L50 14.5Z" fill="#475569"/><ellipse cx="32" cy="38.5" rx="24" ry="20" fill="#18181B"/><circle cx="22" cy="36.8" r="5.2" fill="#FACC15"/><circle cx="42" cy="36.8" r="5.2" fill="#FACC15"/><ellipse cx="22" cy="36.8" rx="2.4" ry="3.8" fill="#09090B"/><ellipse cx="42" cy="36.8" rx="2.4" ry="3.8" fill="#09090B"/><circle cx="23.5" cy="34.8" r="1.5" fill="#FFFFFF"/><circle cx="43.5" cy="34.8" r="1.5" fill="#FFFFFF"/><ellipse cx="14.5" cy="43" rx="4" ry="2.2" fill="#F472B6" fill-opacity="0.72"/><ellipse cx="49.5" cy="43" rx="4" ry="2.2" fill="#F472B6" fill-opacity="0.72"/><path d="M29.8 42.6L32 44.8L34.2 42.6H29.8Z" fill="#FB7185"/><path d="M27.8 47.4Q30 49.8 32 47.6Q34 49.8 36.2 47.4" stroke="#E4E4E7" stroke-width="1.9" stroke-linecap="round"/><path d="M26 56L32 58.5L38 56" stroke="#EF4444" stroke-width="2.8" stroke-linecap="round"/><circle cx="32" cy="59" r="2.6" fill="#FACC15"/></svg>',
    },
    {
        "id": "rabbit",
        "label": "Thỏ Trắng",
        "bg": "#FCE1F0",
        "fg": "#9D174D",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#FCE1F0"/><ellipse cx="32" cy="62" rx="19" ry="10" fill="#FFFFFF"/><ellipse cx="20" cy="15" rx="7.2" ry="15.5" transform="rotate(-12 20 15)" fill="#FFFFFF" stroke="#F472B6" stroke-width="2.2"/><ellipse cx="44" cy="15" rx="7.2" ry="15.5" transform="rotate(12 44 15)" fill="#FFFFFF" stroke="#F472B6" stroke-width="2.2"/><ellipse cx="20" cy="16.5" rx="3.6" ry="10" transform="rotate(-12 20 16.5)" fill="#FBCFE8"/><ellipse cx="44" cy="16.5" rx="3.6" ry="10" transform="rotate(12 44 16.5)" fill="#FBCFE8"/><ellipse cx="32" cy="40" rx="23.5" ry="19.5" fill="#FFFFFF" stroke="#F472B6" stroke-width="2.2"/><circle cx="22" cy="38" r="4.5" fill="#272030"/><circle cx="42" cy="38" r="4.5" fill="#272030"/><circle cx="23.6" cy="36.3" r="1.7" fill="#FFFFFF"/><circle cx="43.6" cy="36.3" r="1.7" fill="#FFFFFF"/><circle cx="20.6" cy="39.8" r="0.9" fill="#FFFFFF"/><circle cx="40.6" cy="39.8" r="0.9" fill="#FFFFFF"/><ellipse cx="14.8" cy="44" rx="4.6" ry="2.7" fill="#F9A8D4" fill-opacity="0.9"/><ellipse cx="49.2" cy="44" rx="4.6" ry="2.7" fill="#F9A8D4" fill-opacity="0.9"/><ellipse cx="32" cy="43.2" rx="2.8" ry="1.9" fill="#EC4899"/><path d="M27.8 46.8Q30 49.5 32 47.2Q34 49.5 36.2 46.8" stroke="#EC4899" stroke-width="2" stroke-linecap="round"/></svg>',
    },
    {
        "id": "cat",
        "label": "Mèo Mướp",
        "bg": "#FEF0C7",
        "fg": "#92400E",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#FEF0C7"/><ellipse cx="32" cy="61" rx="20" ry="10" fill="#F59E0B"/><path d="M10 9L27 20L12 33L10 9Z" fill="#F59E0B"/><path d="M54 9L37 20L52 33L54 9Z" fill="#F59E0B"/><path d="M14 14.5L23.5 21L15 28.5L14 14.5Z" fill="#FDE68A"/><path d="M50 14.5L40.5 21L49 28.5L50 14.5Z" fill="#FDE68A"/><ellipse cx="32" cy="38.5" rx="24" ry="20" fill="#FBBF24"/><path d="M27.5 19.5V26M32 18.8V26.5M36.5 19.5V26" stroke="#B45309" stroke-width="2.6" stroke-linecap="round"/><circle cx="22" cy="37" r="4.5" fill="#291A14"/><circle cx="42" cy="37" r="4.5" fill="#291A14"/><circle cx="23.6" cy="35.3" r="1.7" fill="#FFFFFF"/><circle cx="43.6" cy="35.3" r="1.7" fill="#FFFFFF"/><circle cx="20.6" cy="38.8" r="0.9" fill="#FFFFFF"/><circle cx="40.6" cy="38.8" r="0.9" fill="#FFFFFF"/><ellipse cx="15" cy="43" rx="4.4" ry="2.5" fill="#FDA4AF" fill-opacity="0.85"/><ellipse cx="49" cy="43" rx="4.4" ry="2.5" fill="#FDA4AF" fill-opacity="0.85"/><path d="M29.4 42.5L32 45.2L34.6 42.5H29.4Z" fill="#E11D48"/><path d="M27.2 47.4Q29.8 50.2 32 47.6Q34.2 50.2 36.8 47.4" stroke="#78350F" stroke-width="2.1" stroke-linecap="round"/><path d="M6.5 39.5H15M6.5 44.5H15M49 39.5H57.5M49 44.5H57.5" stroke="#92400E" stroke-width="2" stroke-linecap="round"/></svg>',
    },
    {
        "id": "shiba",
        "label": "Cún Shiba",
        "bg": "#FFECD2",
        "fg": "#9A3412",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#FFECD2"/><ellipse cx="32" cy="61" rx="20" ry="10" fill="#F59E0B"/><path d="M9 11L26 21L13 34L9 11Z" fill="#D97706"/><path d="M55 11L38 21L51 34L55 11Z" fill="#D97706"/><ellipse cx="32" cy="38.5" rx="24.5" ry="20.5" fill="#F59E0B"/><path d="M9.5 40.5C13 52 22 58.5 32 58.5C42 58.5 51 52 54.5 40.5C48 39 41.5 36.5 32 40.5C22.5 36.5 16 39 9.5 40.5Z" fill="#FFFDF5"/><ellipse cx="23.5" cy="29.5" rx="3.4" ry="2" fill="#FFFDF5"/><ellipse cx="40.5" cy="29.5" rx="3.4" ry="2" fill="#FFFDF5"/><circle cx="22" cy="37.5" r="4.4" fill="#291A14"/><circle cx="42" cy="37.5" r="4.4" fill="#291A14"/><circle cx="23.5" cy="35.8" r="1.6" fill="#FFFFFF"/><circle cx="43.5" cy="35.8" r="1.6" fill="#FFFFFF"/><ellipse cx="14.5" cy="43.5" rx="4.5" ry="2.6" fill="#FCA5A5" fill-opacity="0.82"/><ellipse cx="49.5" cy="43.5" rx="4.5" ry="2.6" fill="#FCA5A5" fill-opacity="0.82"/><ellipse cx="32" cy="43.2" rx="3.8" ry="2.7" fill="#291A14"/><path d="M27.5 48.2Q30 51.2 32 48.8Q34 51.2 36.5 48.2" stroke="#291A14" stroke-width="2.1" stroke-linecap="round"/></svg>',
    },
    {
        "id": "panda",
        "label": "Gấu Trúc",
        "bg": "#D1FAE5",
        "fg": "#166534",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#D1FAE5"/><ellipse cx="32" cy="61" rx="20" ry="10" fill="#1F2937"/><circle cx="14.5" cy="17" r="9.5" fill="#1F2937"/><circle cx="49.5" cy="17" r="9.5" fill="#1F2937"/><ellipse cx="32" cy="38.5" rx="24" ry="20.5" fill="#FFFFFF" stroke="#1F2937" stroke-width="2.2"/><ellipse cx="21" cy="37.5" rx="7.2" ry="8.4" transform="rotate(-15 21 37.5)" fill="#1F2937"/><ellipse cx="43" cy="37.5" rx="7.2" ry="8.4" transform="rotate(15 43 37.5)" fill="#1F2937"/><circle cx="22.2" cy="35.8" r="2.7" fill="#FFFFFF"/><circle cx="41.8" cy="35.8" r="2.7" fill="#FFFFFF"/><circle cx="20.5" cy="39" r="1.1" fill="#FFFFFF"/><circle cx="43.5" cy="39" r="1.1" fill="#FFFFFF"/><ellipse cx="14.5" cy="45.5" rx="4.2" ry="2.4" fill="#FDA4AF" fill-opacity="0.88"/><ellipse cx="49.5" cy="45.5" rx="4.2" ry="2.4" fill="#FDA4AF" fill-opacity="0.88"/><ellipse cx="32" cy="44" rx="4" ry="2.7" fill="#1F2937"/><path d="M27.5 48.8Q30 51.4 32 49.2Q34 51.4 36.5 48.8" stroke="#1F2937" stroke-width="2.1" stroke-linecap="round"/></svg>',
    },
    {
        "id": "owl",
        "label": "Cú Mèo",
        "bg": "#E9D5FF",
        "fg": "#5B21B6",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#E9D5FF"/><ellipse cx="32" cy="61" rx="20" ry="10" fill="#7C3AED"/><path d="M10 12L23 20L13 30L10 12Z" fill="#6D28D9"/><path d="M54 12L41 20L51 30L54 12Z" fill="#6D28D9"/><ellipse cx="32" cy="38.5" rx="24" ry="21" fill="#8B5CF6"/><ellipse cx="32" cy="52" rx="14" ry="9" fill="#DDD6FE"/><circle cx="21.8" cy="35.5" r="9.6" fill="#FAF5FF"/><circle cx="42.2" cy="35.5" r="9.6" fill="#FAF5FF"/><circle cx="21.8" cy="35.5" r="4.8" fill="#1E1B4B"/><circle cx="42.2" cy="35.5" r="4.8" fill="#1E1B4B"/><circle cx="23.5" cy="33.6" r="1.8" fill="#FFFFFF"/><circle cx="43.9" cy="33.6" r="1.8" fill="#FFFFFF"/><ellipse cx="13.5" cy="43.5" rx="3.8" ry="2.2" fill="#F9A8D4" fill-opacity="0.82"/><ellipse cx="50.5" cy="43.5" rx="3.8" ry="2.2" fill="#F9A8D4" fill-opacity="0.82"/><path d="M28.2 42.5L32 49.5L35.8 42.5H28.2Z" fill="#F59E0B"/></svg>',
    },
    {
        "id": "squirrel",
        "label": "Sóc Nâu",
        "bg": "#FFE4CC",
        "fg": "#7C2D12",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#FFE4CC"/><ellipse cx="32" cy="61" rx="19" ry="10" fill="#EA580C"/><ellipse cx="17" cy="17" rx="7" ry="9.5" transform="rotate(-16 17 17)" fill="#C2410C"/><ellipse cx="47" cy="17" rx="7" ry="9.5" transform="rotate(16 47 17)" fill="#C2410C"/><ellipse cx="17.8" cy="18.2" rx="3.5" ry="5.8" transform="rotate(-16 17.8 18.2)" fill="#FED7AA"/><ellipse cx="46.2" cy="18.2" rx="3.5" ry="5.8" transform="rotate(16 46.2 18.2)" fill="#FED7AA"/><ellipse cx="32" cy="39" rx="24.5" ry="20" fill="#EA580C"/><ellipse cx="32" cy="46.5" rx="17.5" ry="12" fill="#FFF7ED"/><circle cx="22" cy="35.5" r="4.5" fill="#291A14"/><circle cx="42" cy="35.5" r="4.5" fill="#291A14"/><circle cx="23.6" cy="33.8" r="1.7" fill="#FFFFFF"/><circle cx="43.6" cy="33.8" r="1.7" fill="#FFFFFF"/><ellipse cx="14.5" cy="43" rx="4.5" ry="2.6" fill="#FDA4AF" fill-opacity="0.82"/><ellipse cx="49.5" cy="43" rx="4.5" ry="2.6" fill="#FDA4AF" fill-opacity="0.82"/><ellipse cx="32" cy="42" rx="3.1" ry="2.2" fill="#431407"/><path d="M27.8 46.8Q30 49.5 32 47.2Q34 49.5 36.2 46.8" stroke="#431407" stroke-width="2" stroke-linecap="round"/></svg>',
    },
    {
        "id": "otter",
        "label": "Rái Cá",
        "bg": "#D8F0FE",
        "fg": "#075985",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#D8F0FE"/><ellipse cx="32" cy="61" rx="20" ry="10" fill="#B45309"/><circle cx="12.5" cy="25" r="6.8" fill="#92400E"/><circle cx="51.5" cy="25" r="6.8" fill="#92400E"/><circle cx="13" cy="25.5" r="3.2" fill="#FDE68A"/><circle cx="51" cy="25.5" r="3.2" fill="#FDE68A"/><ellipse cx="32" cy="39" rx="24.5" ry="20" fill="#B45309"/><ellipse cx="32" cy="43.5" rx="17" ry="13" fill="#FEF3C7"/><circle cx="21.5" cy="35.5" r="4.4" fill="#291A14"/><circle cx="42.5" cy="35.5" r="4.4" fill="#291A14"/><circle cx="23.1" cy="33.8" r="1.6" fill="#FFFFFF"/><circle cx="44.1" cy="33.8" r="1.6" fill="#FFFFFF"/><ellipse cx="14.5" cy="42" rx="4.2" ry="2.4" fill="#FCA5A5" fill-opacity="0.8"/><ellipse cx="49.5" cy="42" rx="4.2" ry="2.4" fill="#FCA5A5" fill-opacity="0.8"/><ellipse cx="32" cy="41.8" rx="4.6" ry="3.2" fill="#451A03"/><path d="M27.5 47.4Q32 51 36.5 47.4" stroke="#451A03" stroke-width="2.2" stroke-linecap="round"/></svg>',
    },
    {
        "id": "capybara",
        "label": "Capybara",
        "bg": "#FDE68A",
        "fg": "#78350F",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#FDE68A"/><ellipse cx="32" cy="61" rx="21" ry="10" fill="#B45309"/><circle cx="32" cy="14" r="7.2" fill="#F97316"/><path d="M32 6.8C34.5 4.2 37.5 4.4 38.8 6.4" stroke="#15803D" stroke-width="2.4" stroke-linecap="round"/><ellipse cx="14" cy="24.5" rx="5.5" ry="6.5" fill="#92400E"/><ellipse cx="50" cy="24.5" rx="5.5" ry="6.5" fill="#92400E"/><rect x="8.5" y="21" width="47" height="37" rx="19" fill="#B45309"/><ellipse cx="32" cy="45.5" rx="17.5" ry="11.5" fill="#92400E"/><path d="M18 35.5H26.5M37.5 35.5H46" stroke="#1C1917" stroke-width="3" stroke-linecap="round"/><ellipse cx="14.5" cy="41.5" rx="4.3" ry="2.4" fill="#FCA5A5" fill-opacity="0.8"/><ellipse cx="49.5" cy="41.5" rx="4.3" ry="2.4" fill="#FCA5A5" fill-opacity="0.8"/><circle cx="28" cy="43.5" r="1.8" fill="#1C1917"/><circle cx="36" cy="43.5" r="1.8" fill="#1C1917"/><path d="M28.5 49Q32 52 35.5 49" stroke="#1C1917" stroke-width="2.1" stroke-linecap="round"/></svg>',
    },
    {
        "id": "penguin",
        "label": "Cánh Cụt",
        "bg": "#DBEAFE",
        "fg": "#1E3A8A",
        "svg": '<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="32" cy="32" r="32" fill="#DBEAFE"/><ellipse cx="32" cy="39" rx="24" ry="23" fill="#1E293B"/><path d="M13 41C13 30 21 26 32 31C43 26 51 30 51 41C51 53 43 60 32 60C21 60 13 53 13 41Z" fill="#FFFFFF"/><circle cx="22" cy="37.5" r="4.5" fill="#0F172A"/><circle cx="42" cy="37.5" r="4.5" fill="#0F172A"/><circle cx="23.6" cy="35.8" r="1.7" fill="#FFFFFF"/><circle cx="43.6" cy="35.8" r="1.7" fill="#FFFFFF"/><circle cx="20.6" cy="39.3" r="0.9" fill="#FFFFFF"/><circle cx="40.6" cy="39.3" r="0.9" fill="#FFFFFF"/><ellipse cx="15" cy="44" rx="4.4" ry="2.5" fill="#FDA4AF" fill-opacity="0.9"/><ellipse cx="49" cy="44" rx="4.4" ry="2.5" fill="#FDA4AF" fill-opacity="0.9"/><path d="M26.5 43.2Q32 50 37.5 43.2Q32 41 26.5 43.2Z" fill="#F59E0B"/></svg>',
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
    "midnight": "penguin",
    "koala": "capybara",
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
