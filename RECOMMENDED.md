# Recommended skills and related items

**Before you install anything.** We have never used 11 of the 27 items below, and we vouch for none of them. These are links the maintainer of this project gathered. They are other people's work, under their own licenses, and, with one exception, nothing of theirs is copied into this project or installed for you. The exception: twelve of Matt Pocock's skills come with Rulestop, his words unchanged under his MIT licence, with our own marked lines on top ([THIRD-PARTY.md](THIRD-PARTY.md)). Each one is marked **Used by us** (with what for, where we say) or **Used by us: no**, which means we have no experience with it. "Used" is not "checked", and whatever you install is at your own risk. Read a project's files before you let them run on your computer. Where an entry says **Used by us: no**, its place here is not a recommendation from experience. We are not affiliated with, sponsored by or endorsed by any maker listed here, Anthropic included; names and trademarks belong to their owners.

A second reader checked the names, licenses, links and prices below on 24 December 2026, but not Xcode's terms or price or the text of Exa's terms, and ran none of the install lines.

Every link was opened on 22 December 2026, and those under Search and read the web and Use a computer or a browser on 24 December 2026. Install lines are the maker's; where we found a switch for usage reports, we added it to the line or named it under Careful. A line we changed in any other way is marked **adapted**. An added `DISABLE_TELEMETRY=1` in front of an `npx skills` line switches off the reports of that installer. Lines that start with `/` are typed inside Claude Code; the others go in your terminal (on Windows PowerShell, set the variable first instead of writing it in front).

## Plan

### superpowers

A method for coding agents: agree the design, plan, then build.

- Maker: obra (Jesse Vincent)
- License: MIT
- Link: <https://github.com/obra/superpowers>
- Careful: It changes how every task is run. To switch off its one usage signal, set `SUPERPOWERS_DISABLE_TELEMETRY=1` (for example under "env" in your Claude Code settings).
- Used by us: yes

```text
/plugin install superpowers@claude-plugins-official
```

### Matt Pocock's skills

Small skills for working through a plan: question it, map a large job, test first.

- Maker: mattpocock (Matt Pocock)
- License: MIT
- Link: <https://github.com/mattpocock/skills>
- Twelve of these skills are here already, with Rulestop ([which](THIRD-PARTY.md)), so installing his plugin as well gives you those twice.
- Careful: The plugin updates itself. Use one install route only, or every skill shows twice.
- Used by us: yes: several, for mapping a large job, test-first code and looking back after it

```text
claude plugin install mattpocock-skills@claude-plugins-official
```

### archify

Draws a diagram of a system or a process as one web page.

- Maker: tt-a1i
- License: Apache-2.0
- Link: <https://github.com/tt-a1i/archify>
- Careful: It looks for updates over the network; keep `ARCHIFY_UPDATE_CHECK_DISABLED=1` set when you use it, not only when you install. The maker's line also adds `archify-pr`; this one leaves it out.
- Used by us: yes

Install line, **adapted** from the maker's (one item and three options left out, switches added):

```text
DISABLE_TELEMETRY=1 ARCHIFY_UPDATE_CHECK_DISABLED=1 npx -y skills@latest add https://archify.si --skill archify --agent claude-code
```

### agency-agents

A large collection of ready-written agents, sorted by kind of work.

- Maker: msitarzewski
- License: MIT (copyright AgentLand Contributors)
- Link: <https://github.com/msitarzewski/agency-agents>
- Careful: The script copies many agent files into your Claude Code folder. Read it first, and each agent's tools: one that names none gets all of yours.
- Used by us: no

```text
git clone https://github.com/msitarzewski/agency-agents && cd agency-agents && ./scripts/install.sh --tool claude-code
```

## Write

### humanizer

Rewrites text that sounds machine-made so it reads like a person.

- Maker: blader (Siqi Chen)
- License: MIT
- Link: <https://github.com/blader/humanizer>
- Careful: Read the result: rewriting can shift a meaning.
- Used by us: yes: to edit drafted text

```text
/plugin marketplace add blader/humanizer
/plugin install humanizer@humanizer
```

### boring-marketing-skills

Marketing help: research, positioning, page and email copy.

- Maker: boringmarketer (Boring Marketing, LLC)
- License: MIT
- Link: <https://github.com/boringmarketer/boring-marketing-skills>
- Careful: Some of the services it names cost money.
- Used by us: no

```text
/plugin marketplace add boringmarketer/boring-marketing-skills
/plugin install boring-marketing@boring-marketing-skills
```

## Build pages

### frontend-design

Guidance so a new page does not look like every other template.

- Maker: anthropics
- License: Apache-2.0
- Link: <https://github.com/anthropics/claude-plugins-official/tree/main/plugins/frontend-design>
- Careful: It is advice to the agent, not a check.
- Used by us: yes: when designing web pages

```text
/plugin install frontend-design@claude-plugins-official
```

### landing-page-design

Rules for building a page meant to get a visitor to act.

- Maker: elayadesign
- License: MIT
- Link: <https://github.com/elayadesign/ai-design-skills>
- Careful: It has strong opinions on layout and type; yours may differ.
- Used by us: yes: when building web pages

```text
DISABLE_TELEMETRY=1 npx skills add elayadesign/ai-design-skills --skill landing-page-design
```

### rampstack skills

A large catalog for the life of a website: brand, content, search, code.

- Maker: rampstackco (RampStack Co.)
- License: MIT
- Link: <https://github.com/rampstackco/claude-skills>
- Careful: Very large; its maker marks some parts as not yet run. Start with a smaller set.
- Used by us: no

```text
/plugin marketplace add rampstackco/claude-skills
/plugin install rampstack-skills@rampstack
```

### ElevenLabs skills

Add voice, sound and speech features through ElevenLabs.

- Maker: elevenlabs
- License: MIT
- Link: <https://github.com/elevenlabs/skills>
- Careful: Needs an ElevenLabs API key and spends your ElevenLabs credits; the free plan has some ([API pricing](https://elevenlabs.io/pricing/api), read 24 December 2026).
- Used by us: no

```text
DISABLE_TELEMETRY=1 npx skills add elevenlabs/skills
```

## Review

### ECC

A large set of reviewer agents, skills and hooks, mostly for code.

- Maker: affaan-m (Affaan Mustafa)
- License: MIT
- Link: <https://github.com/affaan-m/ECC>
- Careful: It adds hooks that run by themselves and it is very large. Get it only from the maker's own channels.
- Used by us: yes

```text
npx ecc-universal@2.2.3 setup
```

### pr-review-toolkit

Agents that review a set of code changes from several sides.

- Maker: anthropics
- License: Apache-2.0
- Link: <https://github.com/anthropics/claude-plugins-official/tree/main/plugins/pr-review-toolkit>
- Careful: Several reviewers use more of your plan.
- Used by us: no

```text
/plugin install pr-review-toolkit@claude-plugins-official
```

### claude-ads

Audits paid advertising accounts from exported data.

- Maker: AgriciDaniel (Daniel Agrici)
- License: MIT
- Link: <https://github.com/AgriciDaniel/claude-ads>
- Careful: Its maker describes account changes behind limits, so give it exports, not access, and never paste a key.
- Used by us: no

```text
/plugin install paid-ads --marketplace agricidaniel/claude-ads
```

## Search and read the web

Start with what your app already has. Take one of the others when a search comes back thin or a page will not open. Each sends what you ask for to another company. Ask before one costs money. What Claude itself can do: [docs/what-claude-can-do.md](docs/what-claude-can-do.md).

### Built-in web search and page reader

Claude Code's own tools, WebSearch and WebFetch: find pages, then read one.

- Maker: Anthropic
- License: Anthropic's terms for your account ([which apply](https://code.claude.com/docs/en/legal-and-compliance))
- Link: <https://code.claude.com/docs/en/tools-reference>
- Price: part of a paid Claude plan (Pro $20 a month, or $200 a year; [pricing](https://claude.com/pricing), read 24 December 2026). With an API key, $10 per 1,000 searches plus tokens, and page reading costs tokens only ([API pricing](https://platform.claude.com/docs/en/about-claude/pricing), read 24 December 2026).
- Needs a key or account: your Claude account, nothing extra
- Leaves your computer: the search words go to Anthropic's search; before a page is read, its site name is checked with Anthropic ([data page](https://code.claude.com/docs/en/data-usage)); what Claude reads goes to Anthropic with the conversation
- Careful: For most pages the reader answers a question about the page, so Claude may not see all of it. It refuses `localhost`. Web search is not offered on Amazon Bedrock.
- Used by us: yes: often

Nothing to install.

### context7

Fetches up-to-date documentation for code libraries.

- Maker: upstash (Upstash, Inc.)
- License: MIT
- Link: <https://github.com/upstash/context7>
- Price: free for 1,000 calls a month; Pro $10 a seat a month ([plans](https://context7.com/plans), read 24 December 2026)
- Needs a key or account: the maker's install line signs you in and makes a key
- Leaves your computer: your questions about libraries go to their service
- Careful: Signs you in and makes an API key; your questions about libraries go to their service.
- Used by us: yes: looking up library documentation

```text
npx ctx7 setup
```

### Exa

A search service that takes a description of the page you want.

- Maker: exa-labs (Exa Labs, Inc.)
- License: the server's code is MIT; the service is under [Exa's terms](https://exa.ai/assets/Exa_Labs_Terms_of_Service.pdf)
- Link: <https://github.com/exa-labs/exa-mcp-server>
- Price: a free balance of $10 each month; search from $4 per 1,000, page contents $1 per 1,000 pages; you may be asked to add a card to verify the account ([pricing](https://exa.ai/pricing), read 24 December 2026)
- Needs a key or account: none to try search and reading at a free rate limit; signing in or a key for its agent tools ([setup](https://exa.ai/docs/reference/exa-mcp))
- Leaves your computer: your search words and the page addresses go to Exa
- Careful: Once you sign in, what it does counts against your own Exa team.
- Used by us: yes: a few times

```text
claude plugin install exa@claude-plugins-official
```

### Firecrawl

Searches and reads pages that the built-in reader cannot, and sells data sets.

- Maker: firecrawl (SideGuide Technologies Inc.)
- License: the server's code is MIT, the main service's code AGPL-3.0; the service is under [Firecrawl's terms](https://firecrawl.dev/terms-of-service) (revised 7 October 2026)
- Link: <https://github.com/firecrawl/firecrawl-mcp-server>
- Price: free, 1,000 credits a month, no card; Hobby $19 a month for 15,000; a page read is 1 credit, a search 2 per 10 results ([pricing](https://www.firecrawl.dev/pricing), read 24 December 2026)
- Needs a key or account: none to start (search, read and parse within daily limits); an account for the data sets ([setup](https://docs.firecrawl.dev/mcp-server/keyless))
- Leaves your computer: your search words and the page addresses go to Firecrawl
- Careful: It costs credits, so keep it for when the free tools failed.
- Used by us: yes: sometimes

```text
claude mcp add --transport http firecrawl https://mcp.firecrawl.dev/v2/mcp
```

### Apify

A store of ready-made scrapers ("Actors") for particular sites.

- Maker: apify (Apify Technologies s.r.o.)
- License: the server's code is MIT; the service is under [Apify's terms](https://docs.apify.com/legal/general-terms-and-conditions) (in force 9 July 2026); each Actor can add its own
- Link: <https://github.com/apify/apify-mcp-server>
- Price: free plan with $5 of usage a month, no card; Starter $19 a month; many Actors charge per result, at their own price ([pricing](https://apify.com/pricing), read 24 December 2026)
- Needs a key or account: yes, an Apify account (sign in from the browser, or a token)
- Leaves your computer: what you ask an Actor for goes to Apify and to whoever made the Actor
- Careful: Actors are made by many people. Read one's page and price before running it, and check the site's own terms.
- Used by us: yes: a few times

```text
/plugin marketplace add apify/apify-claude-code-plugin
/plugin install apify@apify
```

## Use a computer or a browser

Pick the narrowest one that does the job: a browser for web pages, the simulator for a phone app, computer use for everything else.

### The app's own browser

The browser pane inside the Claude desktop app, for building and checking pages.

- Maker: Anthropic
- License: Anthropic's terms for your account
- Link: <https://code.claude.com/docs/en/desktop>
- Price: part of a paid Claude plan (see Built-in web search and page reader)
- Needs a key or account: the desktop app and a paid plan
- Leaves your computer: what Claude reads or screenshots on a page goes to Anthropic with the conversation
- Careful: Each new site asks for your approval. It is apart from your own browser.
- Used by us: yes: a few times

Nothing to install: it is in the desktop app.

### playwright-cli

Lets the agent open and click through your pages in a real browser.

- Maker: microsoft
- License: Apache-2.0
- Link: <https://github.com/microsoft/playwright-cli>
- Price: free
- Needs a key or account: no
- Leaves your computer: your browser visits the pages; what the agent reads of them goes to your model's maker
- Careful: Installs for your whole computer and downloads browsers. A browser the agent drives can reach whatever it can reach.
- Used by us: yes: page checks and screenshots

```text
npm install -g @playwright/cli@latest
playwright-cli install --skills=claude
```

### Claude in Chrome

A browser extension that lets Claude act in your own Chrome or Edge.

- Maker: Anthropic
- License: Anthropic's terms for your account
- Link: <https://code.claude.com/docs/en/chrome>
- Price: part of a Pro, Max, Ultra, Team or Enterprise plan; not with an API key alone
- Needs a key or account: a Claude plan and the extension
- Leaves your computer: what Claude reads or screenshots in your browser goes to Anthropic with the conversation
- Careful: It uses your signed-in accounts. It stops at a login or CAPTCHA for you to do.
- Used by us: yes: often

Add the extension from the maker's page, then start with `claude --chrome`.

### Computer use

Claude sees your screen and clicks and types in desktop apps.

- Maker: Anthropic
- License: Anthropic's terms for your account
- Link: <https://code.claude.com/docs/en/computer-use>
- Price: part of a Pro, Max or Ultra plan; public beta for Team and Enterprise
- Needs a key or account: a Claude plan signed in through claude.ai. On a Mac, macOS 14 or later; the desktop app also offers it on Windows.
- Leaves your computer: screenshots of the apps you allow go to Anthropic
- Careful: It works on your real desktop. You approve each app. Do not leave private things open in one you approve.
- Used by us: no

Turn it on with `/mcp` in Claude Code, or in the desktop app's settings.

### Phone simulator

Claude builds your iPhone app and taps through it in Apple's simulator.

- Maker: Anthropic (the simulator is Apple's, in Xcode)
- License: Anthropic's terms for your account; Xcode is under Apple's terms (not checked)
- Link: <https://code.claude.com/docs/en/desktop-ios-simulator>
- Price: part of a Pro, Max, Ultra, Team or Enterprise plan (in public beta); price of Xcode not checked
- Needs a key or account: a Mac with macOS 15 or later, Xcode, the desktop app and a paid plan
- Leaves your computer: screenshots and the text on the simulated screen go to Anthropic
- Careful: It drives a pretend phone, never your real one. Do not sign in to real accounts on it.
- Used by us: yes

Ask Claude to run your app in the simulator.

## Research

### last30days

Gathers what people said about a topic in the last month.

- Maker: mvanhorn (Matt Van Horn)
- License: MIT
- Link: <https://github.com/mvanhorn/last30days-skill>
- Careful: Some sources want keys or your own logged-in account; first run can install extra tools.
- Used by us: no

```text
/plugin marketplace add mvanhorn/last30days-skill
/plugin install last30days
```

### social-media-research-skills

Looks into public social media posts and comments.

- Maker: ScrapeCreators
- License: MIT
- Link: <https://github.com/ScrapeCreators/social-media-research-skills>
- Careful: Needs a key from a paid service; check each site's terms.
- Used by us: no

```text
DISABLE_TELEMETRY=1 npx skills add ScrapeCreators/social-media-research-skills
```

## Remember

### claude-md-management

Checks and updates your CLAUDE.md files.

- Maker: anthropics
- License: Apache-2.0
- Link: <https://github.com/anthropics/claude-plugins-official/tree/main/plugins/claude-md-management>
- Careful: It edits the files the organize skill sorts; read its changes.
- Used by us: no

```text
/plugin install claude-md-management@claude-plugins-official
```

### claude-code-setup

Looks at a project and suggests hooks, skills and agents for it.

- Maker: anthropics
- License: Apache-2.0
- Link: <https://github.com/anthropics/claude-plugins-official/tree/main/plugins/claude-code-setup>
- Careful: Treat its suggestions as suggestions.
- Used by us: no

```text
/plugin install claude-code-setup@claude-plugins-official
```
