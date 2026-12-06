# Prompt sources — where to find reference prompts

A curated map of public prompt libraries, collected 2026-12-06 from a
community roundup post (@sandmrk, "15 GPT Image prompt sites") plus one
reader addition. Counts below are the sites' own claims at collection
time, not audited figures. The point of this page is speed: when a
shot needs a reference look, start here instead of searching blind.

## The map

| # | Site | What it holds | Use it for |
|---|------|---------------|------------|
| 1 | AIART.PICS (aiart.pics) | Large mixed library across Gemini / ChatGPT / Midjourney / Stable Diffusion (site claims 12,000+; its card says 2,000+ curated) | First stop for a general look or style direction |
| 2 | MeiGen (meigen.ai) | GPT Image, Nano Banana and **Seedance video** prompt sections, copy-ready | Video prompt structures for Seedance-style generation |
| 3 | YouMind (youmind.com/zh-TW/prompts) | GPT Image 2 section, updated daily | Fresh image-prompt patterns; corpus-mining examples |
| 4 | Awesome GPT Image 2 (davidwuw0811-boop.github.io/awesome-gpt-image2-prompts) | Open-source prompt collection site backed by a GitHub repo | Study how a prompt collection is organised and categorised |
| 5 | Banana Pro AI (bananaproai.com/zh/prompts) | Free GPT Image prompt library | Quick single-image references |
| 6 | Cuty AI (cuty.ai) | Prompts **with reference images**, copy by effect | The fastest on-ramp: match the picture first, then read its prompt |
| 7 | LeaderAI (leaderai.top) | GPT Image 2 prompt library | Backup image references |
| 8 | GPT-Image2 Canghe (gpt-image2.canghe.ai) | Personally maintained prompt site | Curated, opinionated picks |
| 9 | Cyberbara (cyberbara.com/zh/gpt-image-2) | Built on the open-source awesome-gpt-image project | Browsable gallery over an open dataset |
| 10 | 2slides (2slides.com/zh-CN/products) | GPT Image 2 prompt product pages | Slide/deck visuals and layout references |
| 11 | OpenNana (opennana.com/awesome-prompt-gallery) | Prompt gallery | Visual browsing by result |
| 12 | prompts.chat | Long-running prompt community (also the f/prompts.chat GitHub project) | General-purpose prompt patterns across domains |
| 13 | AI art gallery 丹青画廊 (aiartg.github.io) | Personal gallery site by @sandmrk | Eastern-aesthetics portrait references |
| 14 | Alex · Selin (alexselin.com) | Search-by-name image results | Portrait/name-driven references |
| 15 | Muse share page (muse.ai/s/…) | One creator's AI works portfolio | Portfolio-style presentation references |
| 16 | YOOAI (yooai.site) | Reader-added in the replies; claims 6,000+ cases with Image / Video / Articles / Collections sections | Video cases and collections browsing |

## House rules for using these sources

1. **Reference, don't transplant.** A found prompt is a starting
   point: extract its structure (section order, light placement,
   defect choices), then rewrite it in our own words for our subject.
   Verbatim reuse of someone's prompt text in shipped examples is not
   allowed.
2. **Credit where structure came from.** When a technique enters our
   workflow from a named source, the workflow note names the source
   (see the shot-card method credit in the Forge workflow skill).
3. **Licence discipline.** Open-source collections (Awesome GPT
   Image 2, Cyberbara's upstream, prompts.chat) may be studied at
   structure level freely; unclear-licence sites: learn the method
   and the interface, do not copy assets or bulk text into this repo.
4. **Verify before trusting numbers.** Library sizes and star counts
   on roundup posts are claims. Check the site itself before quoting
   any figure in our own posts or docs.
5. **Run everything through the lint.** Any adapted prompt must pass
   `promptforge lint-prompt` (no empty filler words, named negatives,
   chained states) before it is used in production — a pretty
   reference prompt that fails the lint gets rewritten, not shipped.

## A 3-minute workflow

1. Need a look? Open Cuty AI (match by picture) or AIART.PICS.
2. Need a video prompt pattern? MeiGen's Seedance section, then
   rebuild it as a shot card (`promptforge shotcard`, or
   `build_shot_card` in code): lights first, 2-3 defect families.
3. Need cover/poster ideas? 2slides for layout, OpenNana for gallery
   browsing, then render our own share card from the storyboard.
4. Adapt, lint, shoot one test frame, compare against the reference,
   keep only what survives the comparison.
