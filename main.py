import discord
from discord.ext import commands
from config import token
from logic import Pokemon

# Bot için yetkileri/intents ayarlama
intents = discord.Intents.default()
intents.messages = True
intents.message_content = True
intents.guilds = True

bot = commands.Bot(command_prefix='!', intents=intents)

@bot.event
async def on_ready():
    # Bot açılır açılmaz JSON’dan yükle
    Pokemon.load_all()
    print(f'Giriş yapıldı:  {bot.user.name}')

@bot.command()
async def go(ctx):
    author = ctx.author.name
    if author not in Pokemon.pokemons.keys():
        pokemon = Pokemon(author)
        await ctx.send(await pokemon.info())
        image_url = await pokemon.show_img()
        if image_url:
            embed = discord.Embed()
            embed.set_image(url=image_url)
            await ctx.send(embed=embed)
        else:
            await ctx.send("Pokémonun görüntüsü yüklenemedi!")
    else:
        await ctx.send("Zaten kendi Pokémonunuzu oluşturdunuz!")

@bot.command()
async def feed(ctx):
    author = ctx.author.name
    if author not in Pokemon.pokemons:
        await ctx.send("Önce `!go` yazıp Pokémonunu oluşturmalısın.")
        return
    pokemon = Pokemon.pokemons[author]
    await ctx.send(await pokemon.feed())

@bot.command()
async def train(ctx):
    author = ctx.author.name
    if author not in Pokemon.pokemons:
        await ctx.send("Önce `!go` yazıp Pokémonunu oluşturmalısın.")
        return
    pokemon = Pokemon.pokemons[author]
    await ctx.send(await pokemon.train())

@bot.command()
async def status(ctx):
    author = ctx.author.name
    if author not in Pokemon.pokemons:
        await ctx.send("Önce `!go` yazıp Pokémonunu oluşturmalısın.")
        return
    pokemon = Pokemon.pokemons[author]
    await ctx.send(await pokemon.info())
    await ctx.send(pokemon.achievements_text())

@bot.command()
async def stats(ctx):
    author = ctx.author.name
    if author not in Pokemon.pokemons:
        await ctx.send("Önce `!go` yazıp Pokémonunu oluşturmalısın.")
        return
    pokemon = Pokemon.pokemons[author]
    text = await pokemon.stats_text()
    await ctx.send("📊 **Base Stats**\n" + text)

@bot.command()
async def helpme(ctx):
    await ctx.send(
        "**Komutlar:**\n"
        "- `!go` : Pokémon oluştur\n"
        "- `!feed` : Pokémon besle (XP + level)\n"
        "- `!train` : Antrenman yap\n"
        "- `!status` : Pokémon bilgisi + başarılar\n"
        "- `!stats` : Base statları göster\n"
        "\nNot: Nadir Pokémon (✨Shiny / 💎Rare Drop / 👑Legendary / 🌟Mythical) büyük bonus verir!"
    )

bot.run(token)