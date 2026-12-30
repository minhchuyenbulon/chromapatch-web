import re


def normalize_display_text(text: str) -> str:
    if not text:
        return ""
    s = str(text)

    # Gỡ bỏ cặp dấu bọc LaTeX $...$, $$...$$, \(...\), \[...\]
    s = re.sub(r"\$\$(.*?)\$\$", r"\1", s, flags=re.DOTALL)
    s = re.sub(r"(?<!\\)\$([^$\n]+?)(?<!\\)\$", r"\1", s)
    s = s.replace(r"\(", "").replace(r"\)", "").replace(r"\[", "").replace(r"\]", "")

    # Thay thế các lệnh LaTeX phổ biến trong hóa học & đo màu CIELAB
    replacements = [
        (r"\\Delta\s*E\^?\*?_?\{?00\}?", "ΔE*₀₀"),
        (r"\\Delta\s*\\text\{pH\}", "ΔpH"),
        (r"\\Delta\s*pH", "ΔpH"),
        (r"\\Delta", "Δ"),
        (r"L\^\*", "L*"),
        (r"a\^\*", "a*"),
        (r"b\^\*", "b*"),
        (r"_\{00\}", "₀₀"),
        (r"_00\b", "₀₀"),
        (r"_\{0\}", "₀"),
        (r"_0\b", "₀"),
        (r"\^\\circ", "°"),
        (r"\\circ", "°"),
        (r"\\pm", "±"),
        (r"\\times", "×"),
        (r"\\rightarrow", "→"),
        (r"\\to\b", "→"),
        (r"\\approx", "≈"),
        (r"\\leq", "≤"),
        (r"\\geq", "≥"),
        (r"\\;", " "),
        (r"\\,", " "),
    ]
    for pat, rep in replacements:
        s = re.sub(pat, rep, s)

    # Gỡ bỏ \text{...} và \mathrm{...}
    s = re.sub(r"\\(?:text|mathrm|mathbf)\{([^}]*)\}", r"\1", s)
    # Dọn dấu ngoặc nhọn dư thừa quanh số/ký tự đơn
    s = re.sub(r"\{([A-Za-z0-9*₀₁₂₃₄₅₆₇₈₉.+\-]+)\}", r"\1", s)
    return s
