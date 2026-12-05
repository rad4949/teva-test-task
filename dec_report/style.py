from pathlib import Path

# Палітра з https://www.teva.ua/ (theme.teva.css та логотип)
BLUE = "#005670"
GREEN = "#00A03B"
LIME = "#AFCB37"
TEAL = "#3C7E79"
TURQUOISE = "#00ACA8"
CANVAS = "#F2F2F2"
GRID = "#D9D9D9"
TEXT = "#1F2D33"
MUTED = "#5F6B70"

# Montserrat для заголовків і Noto Sans для тексту (OFL): відкриті замінники Teva Sans,
# у якого немає кирилиці
FONTS_DIR = Path(__file__).parent / "fonts"
HEADING_FONT = FONTS_DIR / "Montserrat-Bold.ttf"
BODY_FONT = FONTS_DIR / "NotoSans-Regular.ttf"
BODY_BOLD_FONT = FONTS_DIR / "NotoSans-Bold.ttf"
