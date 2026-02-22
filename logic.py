import aiohttp  # Eşzamansız HTTP istekleri için bir kütüphane
import random  # Rastgele sayı üretmek için bir kütüphane
import json
import os

class Pokemon:
    pokemons = {}

    # JSON kaydı
    SAVE_FILE = "pokemons.json"

    # Nadirlik şansları
    SHINY_CHANCE = 0.01      # %1 shiny
    RARE_DROP_CHANCE = 0.02  # %2 "rare drop" (bonuslu)

    # Bonus XP değerleri (feed için)
    SHINY_BONUS_XP = 150
    RARE_DROP_BONUS_XP = 250
    LEGENDARY_BONUS_XP = 400
    MYTHICAL_BONUS_XP = 500

    def xp_to_next_level(self):
        return 100 * self.level

    def __init__(self, pokemon_trainer):
        self.pokemon_trainer = pokemon_trainer

        # Eğer kullanıcı zaten kayıtlıysa aynı pokemonu döndür (yapı bozulmasın)
        if pokemon_trainer in Pokemon.pokemons:
            existing = Pokemon.pokemons[pokemon_trainer]
            self.__dict__ = existing.__dict__
            return

        # Yeni pokemon oluşturma
        self.pokemon_number = random.randint(1, 1000)

        # Temel alanlar
        self.name = None
        self.types = []
        self.abilities = []
        self.base_stats = {}

        # Seviye / XP / başarı
        self.level = 1
        self.xp = 0
        self.achievements = set()

        # Nadirlik
        self.is_shiny = (random.random() < Pokemon.SHINY_CHANCE)
        self.is_rare_drop = (random.random() < Pokemon.RARE_DROP_CHANCE)
        self.is_legendary = False
        self.is_mythical = False

        # Cache
        self._details_loaded = False

        Pokemon.pokemons[pokemon_trainer] = self
        # ilk yaratılışta kaydet
        Pokemon.save_all()

    # ---------------- JSON SAVE/LOAD ----------------

    def to_dict(self):
        return {
            "pokemon_trainer": self.pokemon_trainer,
            "pokemon_number": self.pokemon_number,
            "name": self.name,
            "types": self.types,
            "abilities": self.abilities,
            "base_stats": self.base_stats,
            "level": self.level,
            "xp": self.xp,
            "achievements": list(self.achievements),
            "is_shiny": self.is_shiny,
            "is_rare_drop": self.is_rare_drop,
            "is_legendary": self.is_legendary,
            "is_mythical": self.is_mythical,
            "_details_loaded": self._details_loaded,
        }

    @classmethod
    def from_dict(cls, d):
        trainer = d.get("pokemon_trainer")
        if not trainer:
            return None

        # Var ise üstüne yaz (aynı kullanıcı)
        obj = cls.__new__(cls)  # __init__ çalışmasın diye
        obj.pokemon_trainer = trainer

        obj.pokemon_number = d.get("pokemon_number", 1)
        obj.name = d.get("name", None)
        obj.types = d.get("types", [])
        obj.abilities = d.get("abilities", [])
        obj.base_stats = d.get("base_stats", {})

        obj.level = d.get("level", 1)
        obj.xp = d.get("xp", 0)
        obj.achievements = set(d.get("achievements", []))

        obj.is_shiny = d.get("is_shiny", False)
        obj.is_rare_drop = d.get("is_rare_drop", False)
        obj.is_legendary = d.get("is_legendary", False)
        obj.is_mythical = d.get("is_mythical", False)

        obj._details_loaded = d.get("_details_loaded", False)

        cls.pokemons[trainer] = obj
        return obj

    @classmethod
    def save_all(cls):
        data = {trainer: p.to_dict() for trainer, p in cls.pokemons.items()}
        try:
            with open(cls.SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            # kaydedemezse bot patlamasın
            pass

    @classmethod
    def load_all(cls):
        if not os.path.exists(cls.SAVE_FILE):
            return

        try:
            with open(cls.SAVE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            # data dict: {trainer: {...}}
            if isinstance(data, dict):
                for trainer, pd in data.items():
                    if isinstance(pd, dict):
                        if "pokemon_trainer" not in pd:
                            pd["pokemon_trainer"] = trainer
                        cls.from_dict(pd)
        except Exception:
            # dosya bozuksa bot yine çalışsın
            return

    # ---------------- API HELPERS ----------------

    async def _fetch_json(self, session: aiohttp.ClientSession, url: str):
        async with session.get(url) as response:
            if response.status == 200:
                return await response.json()
            return None

    async def load_details(self):
        if self._details_loaded:
            return

        url = f'https://pokeapi.co/api/v2/pokemon/{self.pokemon_number}'
        async with aiohttp.ClientSession() as session:
            data = await self._fetch_json(session, url)

            if not data:
                # fallback
                self.name = "pikachu"
                self.types = ["electric"]
                self.abilities = ["static"]
                self.base_stats = {
                    "hp": 35, "attack": 55, "defense": 40,
                    "special-attack": 50, "special-defense": 50, "speed": 90
                }
                self._details_loaded = True
                Pokemon.save_all()
                return

            self.name = data['forms'][0]['name']
            self.types = [t["type"]["name"] for t in data.get("types", [])]
            self.abilities = [a["ability"]["name"] for a in data.get("abilities", [])]

            stats_map = {}
            for s in data.get("stats", []):
                stats_map[s["stat"]["name"]] = s["base_stat"]
            self.base_stats = stats_map

            species_url = data.get("species", {}).get("url")
            if species_url:
                species_data = await self._fetch_json(session, species_url)
                if species_data:
                    self.is_legendary = bool(species_data.get("is_legendary", False))
                    self.is_mythical = bool(species_data.get("is_mythical", False))

        self._details_loaded = True
        Pokemon.save_all()

    async def get_name(self):
        if not self.name:
            await self.load_details()
        return self.name or "Pikachu"

    # ---------------- GAME MECHANICS ----------------

    def _grant_achievement(self, key: str):
        self.achievements.add(key)

    def add_xp(self, amount: int):
        if amount <= 0:
            return []

        gained_levels = []
        self.xp += amount

        if "first_xp" not in self.achievements:
            self._grant_achievement("first_xp")

        while self.xp >= self.xp_to_next_level():
            self.xp -= self.xp_to_next_level()
            self.level += 1
            gained_levels.append(self.level)

            if self.level >= 5:
                self._grant_achievement("level_5")
            if self.level >= 10:
                self._grant_achievement("level_10")

        Pokemon.save_all()
        return gained_levels

    async def info(self):
        await self.load_details()

        rarity_flags = []
        if self.is_shiny:
            rarity_flags.append("✨ SHINY")
        if self.is_rare_drop:
            rarity_flags.append("💎 RARE DROP")
        if self.is_legendary:
            rarity_flags.append("👑 LEGENDARY")
            self._grant_achievement("legendary_caught")
        if self.is_mythical:
            rarity_flags.append("🌟 MYTHICAL")
            self._grant_achievement("mythical_caught")

        Pokemon.save_all()

        rarity_text = (" | " + " ".join(rarity_flags)) if rarity_flags else ""
        types_text = ", ".join(self.types) if self.types else "unknown"
        abilities_text = ", ".join(self.abilities[:3]) if self.abilities else "unknown"

        return (
            f"Pokémonunuzun ismi: **{self.name}**{rarity_text}\n"
            f"Seviye: **{self.level}** | XP: **{self.xp}/{self.xp_to_next_level()}**\n"
            f"Tür(ler): **{types_text}**\n"
            f"Yetenek(ler): **{abilities_text}**"
        )

    async def show_img(self):
        url = f'https://pokeapi.co/api/v2/pokemon/{self.pokemon_number}'
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()

                    if self.is_shiny:
                        img = data['sprites'].get('front_shiny')
                        if img:
                            return img

                    return data['sprites'].get('front_default')
                else:
                    return None

    async def feed(self):
        await self.load_details()

        base_xp = random.randint(20, 45)
        bonus = 0

        if self.is_shiny:
            bonus += Pokemon.SHINY_BONUS_XP
        if self.is_rare_drop:
            bonus += Pokemon.RARE_DROP_BONUS_XP
        if self.is_legendary:
            bonus += Pokemon.LEGENDARY_BONUS_XP
        if self.is_mythical:
            bonus += Pokemon.MYTHICAL_BONUS_XP

        total = base_xp + bonus
        levels = self.add_xp(total)
        self._grant_achievement("first_feed")

        Pokemon.save_all()

        msg = f"🍗 **{self.name}** beslendi! Kazanılan XP: **{total}**"
        if bonus > 0:
            msg += f" (Bonus: +{bonus})"
        if levels:
            msg += "\n📈 Seviye atladı: " + ", ".join([f"**{lvl}**" for lvl in levels])
        return msg

    async def train(self):
        await self.load_details()

        base_xp = random.randint(35, 70)
        bonus = 0

        # train bonusları daha düşük
        if self.is_shiny:
            bonus += 50
        if self.is_rare_drop:
            bonus += 80
        if self.is_legendary:
            bonus += 120
        if self.is_mythical:
            bonus += 150

        total = base_xp + bonus
        levels = self.add_xp(total)
        self._grant_achievement("first_train")

        Pokemon.save_all()

        msg = f"🏋️ **{self.name}** antrenman yaptı! Kazanılan XP: **{total}**"
        if bonus > 0:
            msg += f" (Bonus: +{bonus})"
        if levels:
            msg += "\n📈 Seviye atladı: " + ", ".join([f"**{lvl}**" for lvl in levels])
        return msg

    async def stats_text(self):
        await self.load_details()
        if not self.base_stats:
            return "Stat bulunamadı."

        rename = {"special-attack": "sp_atk", "special-defense": "sp_def"}
        lines = []
        for k, v in self.base_stats.items():
            kk = rename.get(k, k)
            lines.append(f"- **{kk}**: {v}")
        return "\n".join(lines)

    def achievements_text(self):
        if not self.achievements:
            return "Henüz başarı yok."

        mapping = {
            "first_xp": "İlk XP",
            "first_feed": "İlk Besleme",
            "first_train": "İlk Antrenman",
            "level_5": "Seviye 5",
            "level_10": "Seviye 10",
            "legendary_caught": "Legendary Yakalandı",
            "mythical_caught": "Mythical Yakalandı",
        }
        pretty = [mapping.get(a, a) for a in sorted(self.achievements)]
        return "🏅 " + " | ".join(pretty)