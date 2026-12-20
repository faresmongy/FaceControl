"""يولّد data/words_*.txt من حزمة wordfreq (البيانات CC BY-SA 4.0)."""
import re
from pathlib import Path
from wordfreq import top_n_list

BLOCK = set("fuck fucking fucked shit bitch ass dick porn sex sexy pussy cunt nigga nigger whore slut "
            "bastard cock tits damn fucks fucker asshole motherfucker "
            "كس كسم طيز زب شرموطة شرموطه متناك عرص خول قحبة قحبه سكس نيك".split())
OUT = Path(__file__).resolve().parent.parent / "data"
for lang, pattern, extra in (
        ("ar", r"[ء-ي]{2,}", "عايز عاوز محتاج عطشان جعان تعبان الحمد لله إزيك"),
        ("en", r"[a-z']{2,}", "")):
    words = [w for w in top_n_list(lang, 14000) if re.fullmatch(pattern, w) and w not in BLOCK][:8000]
    words += [w for w in extra.split() if w not in words]
    OUT.joinpath(f"words_{lang}.txt").write_text("\n".join(words) + "\n", encoding="utf-8")
    print(lang, len(words))
