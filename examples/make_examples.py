"""Render the slidecut example set (8 formats) through the real render_slideshow tool.

UNSPLASH_ACCESS_KEY=... SLIDECUT_OUTPUT_DIR=../_samples/slidecut-examples uv run python examples/make_examples.py [slug ...]
"""
import asyncio
import json
import sys
from pathlib import Path

from slidecut import server
from slidecut.server import Item as I, Slide as S

only = set(sys.argv[1:])

MOSSY = dict(layout="plug", text="Mossy", badge="free on iOS")

SHOWS = [
    ("what i eat before and after a long run", "FF8A4C",
     "pre and post long run food that actually sits well #running #longrun #runnerfood #marathontraining", [
         S(text="what i eat *before* and *after* a long run", sub="(10k and up, nothing fancy)", photo="unsplash:hLpHUFpfOc4", position=0.25),
         S(layout="grid", text="2-3 hours *before*", sub="nothing greasy, nothing new on race day", items=[
             I(text="oats + banana", note="easy carbs, sits well", photo="unsplash:F-wdTiqETDs"),
             I(text="yogurt + honey", note="carbs and a bit of protein", photo="unsplash:odLdpSRRZtQ"),
             I(text="muesli + milk", note="only if i'm up early", photo="unsplash:vAMjYnnxnPs"),
             I(text="berries + granola", note="keep the bowl small", photo="unsplash:uzdfBCKwKTk")]),
         S(layout="grid", text="within an hour *after*", sub="plus a big glass of water", items=[
             I(text="rice, chicken, greens", note="carbs + protein to refuel", photo="unsplash:DsfxM781CMk"),
             I(text="eggs on rye", note="quick and filling", photo="unsplash:P9h5ngoJuFo"),
             I(text="salmon rice bowl", note="the sunday long run treat", photo="unsplash:a42zTj3g3yI"),
             I(text="grain bowl", note="whatever you'll actually eat", photo="unsplash:GdUgv95_v-k")]),
         S(text="the rule that fixed my long runs", sub="practice your race breakfast on training days",
           photo="unsplash:hLpHUFpfOc4", style="box", darken=0.25),
     ]),
    ("4 lines from marcus aurelius", "E9D8A6",
     "old advice that still works. which one do you need this week? #stoicism #marcusaurelius #meditations #philosophy", [
         S(text="4 lines from *marcus aurelius* i reread every week", sub="(a 1634 translation, so it sounds old)",
           photo="unsplash:JGryJewKrxw", position=0.2),
         S(layout="quote", text="The best kind of revenge is, not to become like unto them.", credit="Marcus Aurelius",
           sub="for when someone treats you badly", photo="unsplash:QLhHlNOu9Lw"),
         S(layout="quote", text="That which is not good for the bee-hive, cannot be good for the bee.",
           credit="Marcus Aurelius", sub="for every 'it only affects me' decision", photo="unsplash:y9ZDbg9PwW0"),
         S(layout="quote", text="In the morning when thou findest thyself unwilling to rise, consider with thyself "
           "presently, it is to go about a man's work that I am stirred up.", credit="Marcus Aurelius",
           sub="the 6am alarm one", photo="unsplash:eFxo4ynVzrQ"),
         S(layout="quote", text="Be not therefore ashamed, whensoever thou must use the help of others.",
           credit="Marcus Aurelius", sub="asking for help is allowed", photo="unsplash:JGryJewKrxw", darken=0.6),
         S(layout="notes", text="the short version", sub="Meditations, tr. Meric Casaubon (1634)", items=[
             "- don't turn into the people who hurt you", "- what's bad for the team is bad for you",
             "- get up. it's work worth doing", "- ask for help sooner"]),
     ]),
    ("you seem way less stressed lately", "34C759",
     "the boring change that gave me my evenings back #worklifebalance #eveningroutine #burnout", [
         S(layout="chat", sub="Today 9:41", photo="unsplash:yY5k-9H7gvA", items=[
             "them: ok what happened, you seem way less stressed lately", "me: i stopped checking work email after 7",
             "them: that's it??", "me: that's most of it honestly"]),
         S(layout="list", text="what changed *after 7pm*", photo="unsplash:eWLLyvUB0Y0", items=[
             "+ phone charges in the kitchen", "+ dinner without a screen", "+ one chapter of a paper book",
             "+ lights low by 10", "no 'quick look' at slack"], sub="two weeks in and i'm keeping it"),
         S(text="try it for one week", sub="worst case you read a few chapters", photo="unsplash:yY5k-9H7gvA", style="box"),
     ]),
    ("3 old books that are easier than you think", "FACC15",
     "all three are free on project gutenberg #booktok #classics #readingchallenge", [
         S(text="3 old books that are *easier to read* than you think", sub="10 pages a day is enough",
           photo="unsplash:gl7joOaABlI", position=0.15),
         S(layout="rating", text="Meditations", credit="Marcus Aurelius", badge="9/10",
           sub="a roman emperor's private notes to himself. short entries, open any page."),
         S(layout="rating", text="The Art of War", credit="Sun Tzu", badge="8/10",
           sub="13 short chapters. reads like a planning guide."),
         S(layout="rating", text="Walden", credit="Henry David Thoreau", badge="7/10",
           sub="two years in a cabin. push through 'economy', it gets better."),
         S(layout="list", text="how to start", items=[
             "1. pick the one with the shortest chapters", "2. 10 pages with your morning coffee",
             "3. bored? stop. come back tomorrow"]),
     ]),
    ("5 ways to actually remember what you read", "7DD3FC", "#studytips #reading #booktok #learning", [
         S(text="5 ways to actually *remember* what you read", photo="unsplash:6rvanRNA2Jc", position=0.3),
         S(text="1. close the book and say it out loud", sub="one minute, no notes", badge="works best for: non-fiction",
           photo="unsplash:1-YQiOijio8", position=0.3),
         S(text="2. write one sentence per chapter", sub="can't? reread the last page", badge="works best for: textbooks",
           photo="unsplash:jGbC-FPO4pk", position=0.35),
         S(text="3. explain it to a friend that night", sub="the bits you skip are the bits you missed",
           badge="works best for: ideas and arguments", photo="unsplash:IR8qEM4rZPc", position=0.25),
         S(text="4. reread your highlights a week later", sub="only the bits you marked",
           badge="works best for: long books", photo="unsplash:4Gi3H-4evlk", position=0.2),
         S(text="5. use one idea the same day", sub="pick one and try it before bed", badge="works best for: self-help",
           photo="unsplash:6rvanRNA2Jc", position=0.3),
         S(**MOSSY, sub="a calm habit tracker for\n10-pages-a-day people",
           items=["a reading streak you can see", "one-line chapter notes", "no ads"]),
     ]),
    ("notes to self after 30 morning walks", "86EFAC", "small things i learned from walking every morning #morningroutine #walking #habits", [
         S(layout="notes", style="hand", text="notes to self", sub="after 30 mornings of walking", photo="unsplash:sjZ4pNskdtc",
           items=["- leave the phone at home (mostly)", "- the first 5 minutes are the worst",
                  "- rain is fine with a hood", "- same route = zero decisions", "- best ideas show up around minute 20",
                  "- coffee tastes better after"]),
         S(**MOSSY, sub="tracks the walks so you\ndon't have to think about it", photo="unsplash:sjZ4pNskdtc",
           items=["a streak you can see", "one tap a day"]),
     ]),
    ("a breakfast that keeps me full till lunch", "FACC15", "10 minute breakfast, no snacking by 11 #breakfastideas #avocadotoast #easyrecipes", [
         S(layout="labels", text="a breakfast that keeps me *full till lunch*", sub="about 10 minutes", photo="unsplash:w1NiWDrp68M",
           items=[I(text="poached egg", at=(24, 63)), I(text="avocado", at=(68, 56)), I(text="sourdough", at=(76, 69)),
                  I(text="chili flakes", at=(44, 50))]),
         S(layout="list", text="why it works (for me)", items=[
             "+ protein from the egg", "+ fat from the avocado", "+ sourdough that actually fills you up", "no sugary cereal at 7am"]),
     ]),
    ("how to be a good friend to an introvert", "F9A8D4", "save this for your introvert friend #introvert #friendship #relatable", [
         S(text="how to be a good friend to *an introvert*", photo="unsplash:NPiHc22eCzg", position=0.3),
         S(text="1. make plans with an end time", sub="\"coffee till 4?\" is a gift", photo="unsplash:EGU0c37idAA"),
         S(text="2. text first, call later", sub="\"free to talk tonight?\" beats a surprise call", photo="unsplash:OfyFZu7rggU"),
         S(text="3. silence isn't awkward", sub="sitting together quietly still counts", photo="unsplash:a4IKXD6TV-E", darken=0.25),
         S(text="4. don't take the early exit personally", sub="leaving at 9 means they had a good time",
           photo="unsplash:NPiHc22eCzg", position=0.3),
     ]),
]


async def main():
    out = []
    for title, accent, caption, slides in SHOWS:
        if only and server._slug(title) not in only:
            continue
        r = await server.render_slideshow(title, slides, accent=accent, caption=caption)
        res = json.loads(r[0])
        print(title, "|", len(res["slides"]), "slides | warnings:", res["warnings"])
        if len(r) > 1 and hasattr(r[1], "data"):
            (Path(res["output_dir"]) / "sheet.jpg").write_bytes(r[1].data)
        out.append(res)


asyncio.run(main())
