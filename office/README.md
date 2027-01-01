# Office

A page that shows your own Claude Code agents as people in rooms around a front desk, with your Codex sessions for the same project beside them, and agents you made for other coding tools or run elsewhere. A desk lights up when that agent is working. Needs Node (tried on 22.19). No packages.

![One sped-up day on the office screen. The sun comes up over a floor of rooms where small people sit at desks, climbs to noon, rain clouds pass, the sun sets, stars and a half moon come out, snow falls at night, and morning comes back.](../docs/gifs/day.gif)

The real office, with a made-up small business. Time is sped up and the weather is made up.

It comes in the same project as [Rulestop](../README.md), in its `office` folder. The office works without Rulestop, and Rulestop works without the office.

## Before you start

- **Node.** A free program that runs the office. Get it from [nodejs.org](https://nodejs.org/en/download).
- **A terminal.** The commands below are typed into one, each followed by Return. On a Mac it is called Terminal ([how to open it](https://support.apple.com/guide/terminal/open-or-quit-terminal-apd5265185d-f365-44cb-8b09-71a064a42125/mac)).
- **Going into a folder.** Type `cd`, then a space, then drag the folder onto the Terminal window ([Apple](https://support.apple.com/guide/terminal/drag-items-into-a-terminal-window-trml106/mac)), then press Return.

## Get it

The project is at https://github.com/AdamDrapkin/rulestop. Both ways below put the office in `~/rulestop/office` (`~` is your home folder).

**If you installed Rulestop** with `claude plugin install`, the office came with it, inside the plugin's own folder. That folder changes when the plugin is updated and goes when it is removed, so copy the office out:

    R="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/rulestop/rulestop/*/ | sort -V | tail -n 1)"
    mkdir -p ~/rulestop
    cp -R "${R}office" ~/rulestop/
    cd ~/rulestop/office

The copy does not update itself. After a plugin update, run these lines again.

**If you did not**, download the project with [git](https://git-scm.com/downloads). Nothing is installed by this:

    git clone https://github.com/AdamDrapkin/rulestop ~/rulestop
    cd ~/rulestop/office

If you already have a copy of the project, go into its `office` folder instead. To update that copy, pull the newest version with git inside it.

The commands below are typed inside the `office` folder.

## Try it with made-up agents

    node bin/demo.mjs

It opens an office of made-up agents that goes through working, needs you, silent, error, stopped and finished in about 30 seconds, then again. Open the address it prints. It reads nothing of yours. Ctrl+C closes it and removes what it made up.

To try it at another size, `node examples/company.mjs --agents 25 --kind software --seed 1 --out /path/to/a/new/folder` writes a simulated company of 1 to 150 agents (`plumber`, `software`, `clinic` or `shipping`): a project folder and a home folder with the record files real agents write. No model is asked, the same seed gives the same company, and it writes only in a new or empty folder, never in your own records. It prints the line that opens it; the jobs in it count as under way for about two minutes. `node examples/company-clock.mjs --agents 25 --kind software` opens the office on such a company and replays its day in a minute, in a temporary folder that goes when you press Ctrl+C. The office's name begins with "Simulated" all the time.

## Cloud sessions

A person's cloud sessions can sit in the office too: a pale figure with a small cloud beside its head, under a plate with its name and role: Senior cloud project lead (who alone wears the crown), Cloud project lead, or Cloud builder, who sits with the lead who called them in. The role and who called whom are only as written down; the office cannot check them. There is no documented way for a program on your computer to list cloud sessions, so the office shows only what whoever started one wrote down, in `.office/cloud.jsonl`: a name, the job in plain words, a room, its role, senior or not, who it answers to, and the times. So a cloud session shows once the office skill has run in that chat and Claude writes it down; one started in a chat where it has not run does not show. To begin, run `/office` in the chat, then ask Claude to start the cloud session and write it down for the office. A figure works only for 30 minutes after the last news. One written as waiting shows as waiting for you. Then it says "Can't tell right now", and after four hours it is gone. This is Claude's cloud only, and it draws on the same plan.

## Add it to Claude Code

1. Put the `office` folder where it will stay (`~/rulestop/office` is fine).
2. Inside it, run:

       mkdir -p ~/.claude/skills
       ln -sfn "$PWD/skill/office" ~/.claude/skills/office

3. Start Claude Code in your project and type `/office`, or say "open my agent office". The first time, Claude Code asks your yes to run the command.
4. "Close my agent office" (or `/office close`) stops this project's office. Other projects' offices stay open.

The link matters: a copy of `skill/office` alone does not work, because it uses the program in the folder.

Asking twice at the same moment still gives one office. Each project has its own office, on the first free port from 4173 to 4192. It stays up after the session ends, until you close it or restart the computer. Nothing records what is running or the address; a running office is found by asking those ports to prove they hold this project's key. The keys are in `<project>/.office/key` and `<project>/.office/computer-key`, readable by you only and kept out of git.

## Start it by hand

    node bin/office.mjs /path/to/your/project

It prints an address with a key in it. Open that. The key sits after `#`, which a browser never sends; the page keeps it for that tab and takes it out of the address. To open the office in another tab, use the printed address again. A second number after the folder changes the port (4173). Ctrl+C closes it. The first time for a project it opens the welcome below, which asks before it reads any agent file or record.

## Which address to open

Open the address the office prints, exactly as printed. It looks like this:

    http://127.0.0.1:4173/#k=<48 letters and numbers>

The number after the colon is the port. It can be 4173 to 4192. If you type `localhost` in place of `127.0.0.1`, the first page sends you to `127.0.0.1`. Keep this address to yourself: the part after `#k=` is the key to your office.

**Two keys.** The address the office prints or opens on the computer holds the computer's key. The address for a phone holds another. Only the computer's key closes the office or changes the sky, so a phone that comes in through a cable or a tunnel, which looks like the computer itself, cannot do either. A browser that names itself an iPhone, iPad or Android is treated as a phone whatever key it has. A browser can claim to be something else, so never copy the computer's address to a phone: it hands over the computer's rights. A bookmark saved before there were two keys still opens the office and changes it, but does not close it or change the sky. For that, open the whole address shown where the office was started, or type /office in Claude Code.

## For you

Pages your agents make for you (a report, questions with pictures, a film) go in `.office/pages/` in your project: every `.html` file there, or a folder there with an `index.html`, appears under "For you" in the top bar, newest first, with a way back to the office on the page.
A page is not trusted: it cannot read or change the office or reach any server (links to other sites do not open in it, and it has no storage in the browser), a link or a hidden file in the folder is not served, and a phone that may open the office may read these pages too.

## Write to your Claude

Off until you switch it on. Then a **Write** button on the page takes a note for your Claude, and shows the Yes or No questions a chat has put to you.

To switch it on, in a terminal on the computer, in the `office` folder, and type `yes` when it asks:

    node bin/set.mjs <project> write on

To take it back:

    node bin/set.mjs <project> write off

- A phone cannot switch it on. With it on, a phone that may open your office can write and answer too.
- A note is read when a chat has run `/office` and is looking. While one waits, the page says "Waiting. A chat is looking." With none, it says "Waiting. No chat is looking. Type /office in your chat and it reads what is waiting."
- "Handed to your chat at 14:05" means the words were given to a chat's command. "Your Claude has read it" shows only once your Claude says so. Until then a note is kept and given again, so it may reach a chat twice.
- A note taken by a command nobody reads, such as a closed chat's wait, still says "Handed to your chat" and does not tell you to type `/office`: type it if no answer comes. "A chat is looking" can stay a few seconds after a wait has ended.
- Two chats open on one project can both get the same note or Yes.
- A note handed to a chat that never says it read it can be dropped a day after the last hand-over, once 50 newer finished ones are kept.
- Letters you cannot see are taken out of notes and questions, as they can hide text. Kept: the joiners inside emoji, the Persian non-joiner between Arabic letters, the Sinhala joiner, the Arabic number signs before a digit, and the flags of England, Scotland and Wales. Other such letters go, also where a language would use them.
- If the answer to a send is lost, the page looks at the list and says what it sees, or that it cannot tell.
- A waiting chat wakes every nine minutes and uses your plan. To stop it, tell it to stop waiting, close it, or switch writing off.
- A question is shown whole, stays open for a limited time (30 minutes unless the chat says otherwise), and takes one answer.
- A note or an answer is never a yes to a permission question of Claude Code or to a Rulestop check, and nothing on the page can approve one. Your Claude is told this; no program forces it to obey.
- Notes and questions are kept in `<project>/.office/notes.json`. A file changed by anything but the office, or an older copy put back, is not believed. Switching off closes every question, and what was in the file is no longer shown.
- A note is up to 2000 characters, and at most 20 wait at a time.
- A program that runs as you on this computer can do what you can: it could switch this on, or write a note as you.

## How safe do you want it?

1. **This computer only.** The safest, and what you get without doing anything. The office listens only on this computer. Nothing is sent anywhere, unless you switch on the weather (see "The sky") or alerts while the page is closed (see "Alerts while the page is closed"). Whoever sits at the unlocked computer can see it.
2. **Your phone too, through Tailscale.** Only devices on your own Tailscale network, and only with the key in the address. The steps are in the next part.
3. **Your phone through ZeroTier or WireGuard.** Only devices you let into that private network, and only with the key in the address. The page is plain http inside it. See "Through ZeroTier or WireGuard".
4. **Other ways** are listed under "Other ways, not accepted yet". The office does not offer them.

Ways that put the page openly on the internet are not offered, and are named there too.

## The sky

![The same floor of rooms under six skies in turn: clear with a sun, clouds, thick fog, falling rain, a dark storm with a bolt of lightning, and falling snow.](../docs/gifs/weather.gif)

The real office, with a made-up small business. Time is sped up and the weather is made up. Rain and snow fall; snow does not settle on the floor.

![A close view of the moon in the office's night sky, going from a thin crescent to full and back to a crescent. Under it the office's own words give the phase, how much is lit, when it sets and how long until the full moon.](../docs/gifs/moon.gif)

The real office, close up on the moon, with the words it shows under the pointer. About four weeks, two days at a step, at the hour of the night the moon stands highest in Denver. Time is sped up. The nights around the new moon are left out: it is not up in the dark.

With nothing typed, the sky, the panels and the light on the floor follow your computer's clock: dawn, day, dusk and night. Nothing is sent for that.

The first welcome asks once: "May the office use your place, so its sky matches yours?" You can type the name of your city, type two numbers, let your browser ask (only after you press its button; your browser may ask its maker's location service), or say no. No is a full answer. An office already set up finds the same question under **The sky**, below the panels.

**What is kept.** Your place, rounded to a tenth of a degree (about seven miles), and your switches, in `<project>/.office/settings.json`, and the city's name if you chose one. The last weather reading in `.office/weather.json`.

**Switches**: choosing a city turns on its sun, moon and stars; everything else is off until you turn it on. They are: sun and shadow, moon, stars, weather, and a Claude FM button. The sun and moon are worked out on your computer; a phone shows no sun or moon.

**A city by name.** The list of cities is part of the office ([GeoNames](https://www.geonames.org), CC BY 4.0). The name you type is looked up on your computer and goes nowhere. **Preview** shows one kind of sky at one hour, marked as a preview, on that page only.

**Who is called.** Only with the weather switched on: every 15 minutes the office program (never the page) asks the US National Weather Service, `api.weather.gov`, sending the rounded place and the program name `rulestop-office`. It covers the United States only. With a reading over 45 minutes old, or none, the sky is plain and the panel says so. The Claude FM button opens `clau.de/radio`, which leads to YouTube, in its own tab; nothing is asked before you press it.

**Turning it off.** Each switch turns off with one press. **Delete my place** removes the place and the stored weather, and with them the spare copies the office leaves when one of those files was damaged (`.broken`) or a write was cut short (`.tmp`). The phone shows the result and can change none of it.

The office sends nothing about your place without that yes and the weather switch.

## A new device, by a code

Your phone or tablet can also get in without the long address. First turn on a way in, as below.

1. At the computer, open **Devices** (the small button by the zoom buttons) and press **Turn on**. Letting devices in by a code is off until you do, and goes off by itself after ten minutes, or when the office is closed. While it is off, no request reaches your screen.
2. On the new device, open the office's address without the key, for example `https://my-computer.tail1234.ts.net`. It shows **Connect this device**. Press **Show a code**.
3. At the computer, the office shows the same six digits, the kind of device and the time. If the codes are the same, press **Yes, let it in**. Yes and no are said at the computer only.

The device gets a key of its own. A code works once and lasts up to three minutes. It ends sooner when the device sleeps or changes to another app for more than 20 seconds; the device then asks for a new one by itself and says so (an address can ask five times in ten minutes). Five devices can wait at a time, one per network address. A card whose request is over stays in its place, greyed, until you close it, and no card takes the place of another. **Yes** does nothing for the first second after a card appears or anything above it changes. **No**, also on a greyed card, stops that address from asking for ten minutes, and holds for what it is asking with now. Somebody with many addresses on your private network could still keep all five places filled; the address and the QR code keep working then.

The device collects its key with a ticket that works only from the address that asked, where the office can know it: Tailscale names the sender, and in a private network the connection shows it. Where a tunnel or a cable brings devices in under the computer’s own address, or a carrier names no sender, they all look like one: there the ticket is not tied to one device, and No stops all of them.

A browser that keeps nothing still gets in, and says that it must ask again next time. The key is never put in the address.

**Devices** (the small button by the zoom buttons) lists the devices let in this way, with name and last visit. **Take out** refuses a device from its next request on, and tells its browser to wipe what this address kept there. A device that is off or away is wiped when it next opens the office, and a browser over plain `http` may keep files it cached. The list does not include devices that use the key address or the QR code: they share one key. The kind of device is what its browser says of itself.

## When the office is updated

An open page loads itself again once the updated office is running. It waits while you type or have a card open.

A worker who has finished keeps the finished sign and green screen for about three minutes.

## Papers on a desk

A job that ended today leaves a paper on the desk of whoever did it, at most four papers a desk (the latest four), with a red bar where a step was refused. Press the top one to open what it stands for; it is then gone from the desk, in that browser. The desk's card lists them too, which is the way to open one on a phone. A helper with no agent file leaves its desk when it ends, so it leaves no paper.

## On your phone, only for you

Off until you turn it on. Your office stays on your computer. Tailscale, a separate program from another company, makes a private network of your own devices and carries the page to your phone. The office does not install or run it. Its free Personal plan is for non-commercial use only; for a business it is $8 per user a month ([pricing](https://tailscale.com/pricing), read 2026-12-22).

For the phone to show the office, the computer must be on and awake, and the office open on it.

Until you have said yes on the welcome page, on the computer, a phone gets nothing from the office, over Tailscale or over your own private network, whatever is already set.

**On the computer**

1. Install Tailscale and sign in ([quickstart](https://tailscale.com/docs/how-to/quickstart), [install](https://tailscale.com/docs/install)).

   The next steps type `tailscale`. On a Mac, if the answer is "command not found", write `/Applications/Tailscale.app/Contents/MacOS/Tailscale` in its place ([command line](https://tailscale.com/docs/reference/tailscale-cli)).
2. In a terminal, see that nothing else is being shared already:

       tailscale serve status

   It should print `No serve config`. If it lists something, the next command can take its place: stop and ask whoever set it up.
3. Turn sharing on. Use the port from your office's address:

       tailscale serve --bg 4173

   Tailscale may first ask you to turn on HTTPS for your network. Know this before you agree: the certificate puts your computer's name and your network's name on a public list ([HTTPS certificates](https://tailscale.com/docs/how-to/set-up-https-certificates)). If the computer's name says too much, rename it first: in Tailscale's admin console, on the Machines page, open the menu beside this computer and choose **Edit machine name** ([machine names](https://tailscale.com/docs/concepts/machine-names)). The command then prints an address like `https://my-computer.tail1234.ts.net` ([serve command](https://tailscale.com/docs/reference/tailscale-cli/serve)).
4. Tell the office that name. `<project>` is the folder you run your agents in: the one you started the office for. To copy its path on a Mac, open the folder in Finder, choose View > Show Path Bar, Control-click the folder in that bar and choose **Copy “folder” as Pathname** ([Apple](https://support.apple.com/guide/mac-help/mchlp1774/mac)). Paste it, between quotes, in place of `<project>`. In the `office` folder:

       node bin/set.mjs <project> phone my-computer.tail1234.ts.net

   Until you do this, the office refuses the phone. It takes only a Tailscale name, ending in `.ts.net`. It prints the address for your phone, with your key in it: treat it like a password.

   To have the phone's camera read the address, so that nobody types it, run:

       node bin/code.mjs <project>

   It draws a code in the terminal, made by the office's own program; nothing is downloaded, sent or saved. The code holds your key: let nobody else photograph it, and clear the screen after. The window must be wide and tall enough to show all of it: the command says how many columns and lines it needs, and shows no code in a window it knows is narrower or shorter. No real camera has been tried on this code yet. Point the camera at it ([iPhone](https://support.apple.com/guide/iphone/scan-a-qr-code-iphe8bda8762/ios), [Samsung](https://www.samsung.com/us/support/answer/ANS10001925/), [Pixel](https://support.google.com/pixelcamera/answer/16561572?hl=en)). If the page asks for the address, type it or copy it: none of these makers says the camera keeps the part after `#`. This was not tried on a real phone.

**On an iPhone** (iOS 16.0 or later, [Tailscale for iOS](https://tailscale.com/docs/install/ios))

1. Install Tailscale on the iPhone and open it.
2. Sign in with the same account as on the computer.
3. Scan the code from step 4 under "On the computer" with the camera (not yet tried with a real camera), or get the phone's address (from step 4, never the computer's) onto the phone. With a Mac, copy it on the Mac and paste it into the iPhone's browser. This is Apple's Universal Clipboard: both need to be near each other, signed in with the same Apple Account, with Bluetooth, Wi-Fi and Handoff on ([Apple](https://support.apple.com/en-us/102430)). Otherwise, type it in by hand.
4. Open it. Keep the address: a new tab needs the whole of it again.

**On an Android phone** (Android 8.0 or later, [Tailscale for Android](https://tailscale.com/docs/install/android))

1. Install Tailscale from Google Play and open it.
2. Tap **Get Started**, accept the VPN configuration and allow notifications.
3. Sign in with the same account as on the computer.
4. Scan the code from step 4 under "On the computer" with the camera (not yet tried with a real camera), or type the address into the phone's browser, all of it.
5. Open it. Keep the address: a new tab needs the whole of it again.

The phone sees your office and can change it. Closing the office is done on the computer. This was not tried on a real iPhone or Android phone, or on a real Tailscale network.

**If the phone stops reaching it**

- Another VPN is on. A phone runs one VPN at a time ([other VPNs](https://tailscale.com/docs/reference/faq/other-vpns)).
- The sign-in ran out. New networks expire device keys after 180 days; sign in again ([key expiry](https://tailscale.com/docs/features/access-control/key-expiry)).
- The computer is asleep or off, or the office is closed.

**See that it is private.** Run `tailscale serve status`. The line with your address must say `(tailnet only)`. If it says `Funnel on`, anyone on the internet can reach the page: turn it off (below). "Tailnet" is your own Tailscale network. Anyone else you have let into that network, or shared this computer with, can reach the address too. Without the key they get no data.

**Keep Funnel off.** Funnel is Tailscale's public option: it puts a page on the open internet ([Funnel](https://tailscale.com/docs/features/tailscale-funnel)). Never run `tailscale funnel` for this. Tailscale's own page says a port is private when the last command for it was `serve`, and public when it was `funnel` ([Serve](https://tailscale.com/docs/features/tailscale-serve)). The office also refuses what arrives marked as Funnel.

**Approve new devices.** In Tailscale's admin console, on the Device management page, turn on device approval. A new device then cannot reach anything until you approve it on the Machines page. You need to be the owner or an admin of the network ([device approval](https://tailscale.com/docs/features/access-control/device-management/device-approval)).

**Turn it off.**

    node bin/set.mjs <project> phone off
    tailscale serve --https=443 off

The first makes the office refuse the phone at once. The second stops Tailscale sharing the port. Do both: `--bg` sharing stays on after a restart, and another program could later use that port. If your office comes back on another port, run step 3 under "On the computer" again with that number.

Use only the command above. Tailscale's raw forwarding options (`--tcp`, `--tls-terminated-tcp`) do not mark what they carry, so the office cannot see that a phone is on the other end.

## On your home screen, and without a connection

This works only on a phone or another computer at an `https` address ([Tailscale](#on-your-phone-only-for-you)). At any other address, ZeroTier and WireGuard among them, nothing is kept. On the computer that runs the office (`127.0.0.1` or `localhost`) nothing is kept either, and there is no button for it.

**Home screen.** In the phone's browser, open the office, press "Put the office on your home screen" at the foot of the page, then your browser's Share or menu button and "Add to Home Screen". The button puts your key back in the address, so the icon holds it: whoever can use your unlocked phone can open the office from the icon. A changed key stops the old icon; add a new one.

**The home screen app stores your key on that phone**, in the app's own storage, so that it can open the office when the phone starts it without the key in the address. Whoever can use your unlocked phone can use it. To take it away, press "Wipe the copy kept here" at the foot of the page, then delete the icon. A browser tab does not store the key.

**What is kept.** The page's own files and the last picture of the office, names and reasons included, each up to a fixed size. The home screen app keeps them by itself; a browser tab only after you press "Keep a copy on this phone". The kept picture does not hold the key, and it opens only where the key is: without it the page asks for the address with the key and shows nobody.

**Without a connection** the office opens as it was last seen, with a line at the top: "No connection to your computer. This is a copy, as it was at 10:33 AM." and a link, "See what is there now". The copy comes only when nothing answers: no answer, a cut or hanging one, a relay that cannot reach the computer, or a network's sign-in answer (status 511). Anything else that answers at that address is shown as it is, a sign-in page sent as an ordinary page too. If your computer answers but something is wrong, the page says "Your computer answers, but not right."

**When the copy goes.** "Wipe the copy kept here" wipes the copy and the stored key at once, and nothing is kept again until you press "Keep a copy on this phone". The copy is also wiped when the office refuses its key, has turned the phone off, or may no longer read your work, once the phone can reach it to hear that; until then the copy stays. If you turn the phone off at your computer, the copy goes but the home screen app still stores your key: on an iPhone, delete the icon to take the key away too; on Android, clear the browser's stored data for the office's address.

Not tried on a real iPhone or Android phone.

## Alerts while the page is closed

Off until you switch it on. If you turn this on, each alert goes through the push service of Apple, Google or Mozilla, encrypted for that phone. The service can see when an alert was sent and from which internet address, not what it says.

1. At your computer, open the office, press Alerts, then **Turn on**.
2. On your phone, open the office over https (see "On your phone, only for you"; the plain http way through ZeroTier or WireGuard cannot take alerts). On an iPhone, first add it to the Home Screen.
3. Press Alerts, then **Allow on this phone**.

The office program has to keep running on your computer: closing the page is fine, closing the office (Ctrl+C) stops the alerts. It tells each thing that waits for you or is stuck once, at most six alerts an hour. The locked screen reads "Something waits for you in the office." If you tick "Say what waits", it shows who and what, on the locked screen too. **Take off** removes a phone, **Turn off** removes all of them. The list holds five phones; a sixth is taken only after one is taken off. Turning phone access off, a new phone key, or deleting `.office` (while the project folder still has other files) forgets every phone and the keys, and you switch alerts on again after a new yes. That needs the note in the settings that alerts were switched on: without it the phones stay in the list, nothing is sent to them, and **Turn off** forgets them. In a project folder with nothing else in it they are kept too, since an empty folder may be a disk that is not mounted. Whatever you switch off or take off is switched off first, also on a full disk; what could not be tidied up after is said. If the office is stopped while an alert is on its way, it sends that one once more after the next start, so a phone may get it twice. Turning the private address off forgets only the phones that came in by it, and the command says how many. If the office cannot read its settings or its list just then, it sends nothing, forgets nothing and says "Can't tell right now". The same holds when its settings were written anew without the note that alerts were switched on: then it stays so until you press Turn off and switch alerts on again. On a disk too full to write the list, no alert goes out until there is room. With the page closed nothing tells you that alerts have stopped: open Alerts to see it.

"Sent" means the push service took the alert, not that it arrived. If a service does not take one, the list says since when; the office tries again after a longer wait each time (up to 30 minutes), and a failed try does not count toward the six. A question answered and asked again within about a minute is told once it has waited five minutes. The keys made for this and the phones' addresses are kept in your own Rulestop folder (`~/.claude/rulestop/office`), outside the project, readable by you only.

## Through ZeroTier or WireGuard

Off until you name an address. The office then listens on that one address as well as on your computer itself. It does not install or run either program. ZeroTier's free Personal plan is for "Personal, non-commercial use" (10 devices, one network; [pricing](https://www.zerotier.com/pricing/), read 2026-12-24).

**What it protects.** ZeroTier and WireGuard encrypt what passes between your devices, and only devices you let in can reach the address. Use a private ZeroTier network, never a public or ad-hoc one, which lets anyone in ([ZeroTier](https://docs.zerotier.com/start/)). ZeroTier's roots see which devices look for each other, and its base layer has no forward secrecy ([protocol](https://docs.zerotier.com/protocol/)). Anyone you let into the network, who also has the key, can see and change your office.

**What it does not.** The page is plain http inside the private network. The browser shows no lock and cannot check that it reached your computer, so only ZeroTier or WireGuard itself protects what is carried. It gives no computer notices.

1. Set up [ZeroTier](https://docs.zerotier.com/start/) or [WireGuard](https://www.wireguard.com/install/) on the computer and the phone, and find the address your computer has **in that private network**. It is four numbers starting `10.`, `192.168.` or `172.16.` to `172.31.`. Other forms, a name and an address with a port are not taken.
2. In the `office` folder:

       node bin/set.mjs <project> private 10.1.2.3

3. Close the office and open it again. It prints the address for your phone, `http://10.1.2.3:4173/#k=…`, with the phone's key in it. There is no code for the camera for this way: copy the address to the phone or type it in.

A phone that comes in this way is a phone because of where it came in: it sees and changes the office, and cannot close it or change the sky. If the address is not on the computer when the office opens (the network is off), the office opens on the computer only and says so; open it again once the network is on. Turn it off with `node bin/set.mjs <project> private off`, which refuses that network at once.

**Your ordinary Wi-Fi is not offered.** Its address has the same form, but there the page travels readable: whoever reads that network's traffic gets your key. The command warns when the address looks like one of your ordinary ones; it cannot always tell.

This was not tried on a real ZeroTier or WireGuard network or a real phone. It was tried between programs on one Mac, over the Mac's own private address.

## Other ways, not accepted yet

The office does not offer these. They are here so that you know what they would mean.

- **The same Wi-Fi, plain http.** Who gets in: anyone on that network who has the key, or reads it as it passes. Not protected: the page does not encrypt anything, and Chrome does not warn for local addresses by default ([Google](https://blog.google/security/chrome-now-warns-before-insecure-http-connections/)).
- **SSH tunnel. Do not use it.** Who gets in: whoever can log in to your computer over SSH. Not protected: it turns on login to the whole computer ([Apple](https://support.apple.com/guide/mac-help/allow-a-remote-computer-to-access-your-mac-mchlp1066/mac)), and what arrives looks like the computer itself. Given the phone's address, it gets a phone's rights and cannot close the office; given the computer's address, it can, unless its browser names itself a phone (tried only with requests built to look like a tunnel's).
- **USB cable, Chrome port forwarding (Android). Do not use it.** Who gets in: the phone on the cable ([Chrome](https://developer.chrome.com/docs/devtools/remote-debugging/local-server)). Not protected: it needs USB debugging on ([Chrome](https://developer.chrome.com/docs/devtools/remote-debugging)), and what arrives looks like the computer itself. A phone whose browser names itself a phone, or that has the phone's address, gets a phone's rights and cannot close the office (tried only with built requests).
- **Cloudflare Tunnel with Access.** Who gets in: the address is on the internet, and only people an Allow policy lets in get through ([Access](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/)). Not protected: one wrong policy leaves the key as the only lock, and the certificate your phone's browser sees is one Cloudflare presents ([SSL](https://developers.cloudflare.com/ssl/concepts/)).
- **Microsoft dev tunnels, private.** Who gets in: by default only the account that made it. Not protected: the encryption ends at Microsoft's service ([security](https://learn.microsoft.com/en-us/azure/developer/dev-tunnels/security)), and it is a preview meant for testing ([overview](https://learn.microsoft.com/en-us/azure/developer/dev-tunnels/overview)). Tunnels that rewrite the address, as this one may, were not tried with the office.

**Openly on the internet: not offered.** Tailscale Funnel, a Cloudflare Tunnel with no Access policy, or a dev tunnel with `--allow-anonymous` puts the page where anyone can try it, and the key is then the only lock. The office refuses what arrives marked as Funnel, and refuses anything carried to it under a name other than the Tailscale name you saved.

## Dashboard

**Dashboard**, at the top of the office, opens your own cards over the whole page. Press a line to change it, mark it done or take it out; type at the foot of a card and press Enter to add one. A card is removed under **Choose cards**, which asks first. A removed card (kept in `.office/records/removed/`) and a line taken out (kept in its card's file) can be put back there. **Back to the office**, or Escape, closes them. A card holds a figure, a list, a list with open and done, or dates coming up. A card of your own starts empty. A figure on it is one you entered, or a count of its lines; the office makes none up.

**It fills itself.** Below your own cards, which keep their place, stand those nobody types into: Needs you, In progress, Planned, Stuck, Finished, and Used and limits, and beside them the next step, handovers, spending limits, decisions, rules, what was noted as done, and helper jobs. They come from the notes your agents keep in the project and from the tools' own records, and are read again every 2 seconds while the dashboard is open. The side panel shows the tickets too. The cards appear once there is something to show.

- Every line says where it is written, such as `tickets/04-order-page.md, line 1`. To change it, change that file. The office never writes to it.
- A card with nothing on it says what would fill it.
- **Planned, In progress, Stuck, Finished** go by the words at the top of each ticket (`Status`, `Owner`, `Blocked by`, `Waiting for`, and if you like `Due`, `Kind`, `Reason`, `Finished`). A claimed ticket that is blocked stands under Stuck, with what blocks it. A status the office does not know is shown under "Can't tell", never guessed. The office takes the ticket's word: it does not check that the work was done.
- **The day a ticket was finished** is the day after `Finished:`, or else the last change of its file, and the line says so. Tickets whose files all changed in the same moment, as after a download, are counted without a day.
- **Kind of work**, where the ticket names none, is suggested from its words, as rooms are.
- **Used** is the tokens Claude Code and Codex wrote in their own records, today and in 7 days. For a limit, only Codex's records are looked at. For everything else the card says "This tool does not say". It is not a bill.

- **Add** takes one line, and a day or a state where the card has one. A figure's line starts with the number. **Change** and **Take out** are on each line, and the last change can be undone once, while the office stays open.
- **Choose cards** asks what you work on and suggests some. You can also name your own, or show a list you already have: a `.csv` or `.md` file inside the project. The office reads that file and never writes it. In a CSV the first row is taken as headings only when every cell is a usual column name (Item, Count, Price and the like), and it is then shown above the lines; any other first row is a line. In Markdown the lines of its bulleted and numbered lists are shown.
- You can ask your agent to add a line ("add the Miller job, Friday"). It uses `skill/office/add.mjs`, goes through the same checks, and the line says your agent added it. This mark tells you which way a line came; it is no proof, since an agent that can write your files can write these too.
- Each card is one plain file in `.office/records/`, which you can read, move or delete. A file that is broken, too large, empty or not a card is said on the page and left as it is. `.office/` stays out of git, so back it up if the cards matter to you.
- Anyone who can open your office, also your phone if you turned that on, can read and change the cards.

## Our agents

With no agents, or fewer than four, the welcome offers **Put in our agents**: Fran (project lead), Bob (builder), Ivy (checks finished work), Margot (reviews it for its reader), Vera (checks claims), Wren (usage and money budget), Cora (writer) and Ash (researcher). The first press shows the files and what each may do; the second writes them to `.claude/agents/` in your project. A file or an agent of the same name is left out and never written over. Your main assistant is named **Nash** and drawn, unless you had named or drawn it, and the card has a way back, which keeps a look you changed after ours. Delete an agent by deleting its file. Renaming one is done in its file's `name:` line; its room and look are then picked again. Each of ours, and Alfred, has a small plate with name and role over the head; it steps back when the floor is seen from far off. No other agent is given one: an agent of your own with one of these names, in place of our file, gets no plate, room or look from us.

**Two main chats.** With two or more Claude Code chats open on one project, each is a lead with its own desk: Main lead 1 is the one open longest. A name you gave a chat stands beside it, and a helper's card says which lead it helps. The bell shows a line once when a second lead arrives, and not again when the chat in that window is cleared. So that a question keeps its line when an older chat closes, `.office/leads.json` notes each chat's session and window. With one chat open nothing changes.

## Removing it

1. Close the office first: "close my agent office", or Ctrl+C where you started it by hand. Removing files does not stop a running office. Do this for each project.
2. If you turned the phone on: `node bin/set.mjs <project> phone off` and `tailscale serve --https=443 off`. If you named a private address: `node bin/set.mjs <project> private off`.
3. Remove the skill, if you added it: `rm ~/.claude/skills/office`.
4. What stays behind: a `.office` folder in every project you opened, with the keys, your records, your settings and looks, the phone name and, if you gave it, your rounded place and the last weather reading. Delete it with `rm -r "<project>/.office"`. A small record for each project also stays in `~/.claude/rulestop/office/`; [the removing steps](../docs/turn-off.md#remove-it) take it away with the rest. If you used alerts while the page is closed, a file ending in `.push.json` stays in `~/.claude/rulestop/office`: it holds the keys, the phones and whether alerts are on. **Turn off** empties it.
5. Delete the `office` folder you used. Removing the Rulestop plugin does not remove your copy.

## The first opening

The first `/office` in a project opens a welcome page. Alfred leads it, in written words.

1. **Hello.** Nothing has been read.
2. **May I look around your project?** It says what is read, what is never read, what the chat sees and how to remove it. **Yes**, **Show me the files first** (names of the files and folders; none is opened) or **No** (nothing is read; type `/office` to come back).
3. **What are you working on?** In your own words, or pick a kind of business. Then **what do you want to see**: cards suggested from your answer, to tick or untick, and your own. Both can be skipped (see "Dashboard").
4. **Your agents**, one line each, with a suggested room that you can change. With many, it says how many are seated and how many listed. With none, it offers to open with only your main session and shows how one agent is made.
5. **The office**, with everyone drawn in a look chosen from what each agent file says. Change a look with a sentence in your own words, **Surprise me** or **Claude decides**, then keep, change or undo. The lists can also be used by hand. **Yes, show me**, offered while a session is listening, has Claude start one small job that only reads.
6. **Go to my office.** The same people are there in the same looks. For the first 10 minutes (assumed) anyone with no work stays at their desk, not working; after that the chair is left empty. From then on `/office` opens it straight away. `/office welcome` runs the welcome again. A welcome left half way goes on where it stopped.

A sentence goes to the Claude Code session that ran `/office`, which waits for it. From its answer the office takes only one look or one room from its own lists; anything else is refused. With no session waiting, the page says so, offers no button that would need one, and leaves typed words in the box.

## What it reads

The list in `src/reads.mjs` is what the welcome shows before your yes; a test fails if a file is opened that it does not cover.

- This project's own record of actions, `.rulestop/state/session-record.jsonl`, if there is one: see "Other tools at work".
- Your project's notes, if they are there: `tickets/` and `.scratch/*/issues/`, `DECISIONS.md` (or a `decisions` or `adr` folder), `RULES.md`, `PROGRESS.md` (or `WORKLOG.md`, `CHANGELOG.md`, `docs/log.md`), `NEXT.md`, `HANDOVER.md` (or `HANDOFF.md`), `handovers/`, `QUESTIONS.md`, and Rulestop's `.rulestop/budget.json` and `.rulestop/packs.json`, which can name other files or another ticket folder in place of these. Their lines are shown as plain text. A link that leads out of the project is not followed.
- Agent files in the project's `.claude/agents` and your `~/.claude/agents`: the header only (name and description).
- Agent files of other tools, if their folders exist: see "Agents from other tools".
- For plugins: Claude Code's list of installed plugins (`~/.claude/plugins/installed_plugins.json`) and, only if it names any, the `enabledPlugins` setting in `~/.claude/settings.json` and the project's `.claude/settings.json` and `.claude/settings.local.json` (these files can hold keys; each is opened whole and the rest is ignored), each switched-on plugin's `.claude-plugin/plugin.json`, and the header of its agent files. Only files inside `~/.claude/plugins/` and, for each plugin, inside its own folder.
- Claude Code's records for this project: each helper's small `.meta.json` (agent name, short title, finished mark) and the record files. Of the last 30 days they are read through for the times alone, and an ended job's for its refused steps. From the end of a record: the last entry's type, its stop reason, whether it is a question or a plan waiting for you, whether it says the turn was interrupted or ended in an error, for an ended job, how many of its steps were refused (from the record's refusal mark, or in records without one from the first words of the error; nothing of it is kept), and the name of the main session's newest tool. Of an open chat's own record the whole of it, for how many tokens it holds, which handover note it wrote, whether it began after `/clear` and was handed the note, and a cloud chat's web address. Of the last 7 days, while the dashboard is open, also the token counts. Those files hold your conversation; the program parses those lines in memory and keeps nothing else.
- `~/.claude/sessions/*.json`, every file, so also those of your other projects: project folder, process number, busy or idle.
- Codex's records, the `.jsonl` files under `~/.codex/sessions` (or `CODEX_HOME`) written to in the last 30 days: of each, the first line, to learn which project folder it belongs to; other projects' files are read no further. This project's files of the last 30 days are read through for the times alone. Of those written to in the last day, also the end (64 KB, up to 4 MB after a long turn): the kind of the last turn event, whether it has a written answer or an error, tool names and call ids. Of the last 7 days, while the dashboard is open, also the token counts and how full Codex's own limit is. Those lines hold your conversation and Codex's instructions; the program parses them in memory and keeps nothing else.
- `.rulestop/log` in the project, if there is one: today's refused actions, the reason only.
- If the project uses git: the first line of the file `STATE` on up to 100 of its branches, on this computer and as last fetched. A line that fits the team status form is shown.
- `.office/business.json`, `settings.json` and `looks.json` in the project: what you set yourself.
- `.office/records/`: your cards. And a `.csv` or `.md` file in the project, only if you chose to show it on a card.
- `.office/notes.json`, if you switched writing on: your notes and the questions put to you. `.office/notes.looking`: when a chat last waited.
- `.office/voices/` and `.office/music/`, if you made them: `lines.json`, and mp3, wav or ogg files. A link that leads outside those folders is not followed.

## What it never does

It does not open your code or `.env` files. Of other projects it opens only the list of open sessions and the first line of each recent Codex record. It does not show or save message text of your conversations. It shows lines of your project's notes (see "What it reads") and follows nothing they say. It makes no connection to the internet, except two you switch on yourself: to the US National Weather Service, if you gave it a place and switched the weather on (see "The sky"), and to the push service of Apple, Google or Mozilla, for alerts while the page is closed (see "Alerts while the page is closed"). It serves only this computer, and your phone if you turn that on (see "On your phone, only for you" and "Through ZeroTier or WireGuard"), and in both cases only to whoever holds the address with its key. It sets no cookie, because a cookie on 127.0.0.1 is sent to every port of the computer and so to any other local program; a browser tab holds the key for this port only and does not store it. A copy of a key is stored by the home screen app and by a device you let in by a code. It writes in `<project>/.office/`, with these exceptions: a small record for each project, and the file for alerts, in your own `~/.claude/rulestop/office/` folder; agent files in the project's `.claude/agents/`, when you press **Put in our agents**; and, only if you turn on the week's limit, your own Claude settings and a `rulestop/week/` folder beside them (see "The week's limit").

## Other tools at work

Grok Build, Antigravity and Copilot CLI get a desk under their own name (through Cursor's file the desk keeps the old name) while the checks see actions from them in this project. It needs Rulestop connected there (`connect.py`). The office reads `.rulestop/state/session-record.jsonl`, which the checks write: the time, the tool, the session, the name of the action and whether it failed. The command in that file is never shown. A tool the office does not know gets a plain desk with its name.

- These tools do not say when they finish, or what was refused. After two minutes without an action the desk says "Can't tell right now"; after half an hour it is gone.
- "Needs you" is shown when Rulestop itself told the tool to ask you. A tool's own permission questions are not seen. The note names the tool, not the session, so with two sessions of one tool it can sit at the wrong desk.
- At most 12 such desks at once.

Tried with made-up records of seven tools and one record left by a real Codex run. No other tool was watched live.

## Codex

Codex needs no setting up: start the office by hand (above) or from Claude Code, and records for this folder are picked up. Only a session started in exactly this folder counts. When Claude Code and Codex both have records here, a person's card says which one they work in; with one tool, no card does. A Codex helper is named by its role (`codex explorer`), or `codex helper`, and has no job title, because Codex's record holds none that is not message text. Helpers are on the floor only while working.

What can be told: working (a turn with no end, written to in the last 2 minutes), not working (the turn ended or was stopped), finished (a helper's turn ended with a written answer and no error), and needs you (the `request_user_input` question has no answer in the record, for up to an hour).

What cannot: whether Codex is still open, so a turn with no end that has been still for 2 minutes is "Can't tell right now", never quiet or silent. A request to approve a command or a change is not written to the record. Refused steps are not counted. A question stays for up to an hour even if Codex was closed on it. Compressed records (`.jsonl.zst`), archived sessions, and records in the older format without a project folder are not read.

This follows Codex's public source at release `rust-v0.179.0` (github.com/openai/codex: `codex-rs/history/src/lib.rs`, `codex-rs/protocol/src/protocol.rs`, `codex-rs/rollout/src/policy.rs`). The format is Codex's own and is not a promise from them.

## Agents from other tools

Agents you defined for these tools, in this project or your home folder, take a desk too. Of each file only the name and description are taken. Only the folders below are opened. A file or folder that is a link leading out is not followed. A wrong file is named in the list and everything else still works. Each folder was taken from the tool's own documentation, read on 2026-12-22:

| Tool | This project | Home folder | Form | Page |
| --- | --- | --- | --- | --- |
| Codex | `.codex/agents/*.toml` | `~/.codex/agents/` | `name`, `description` keys | [subagents](https://developers.openai.com/codex/subagents) |
| Cursor's file layout | `.cursor/agents/*.md` | `~/.cursor/agents/` | header; no `name`: the file's name | [subagents](https://cursor.com/docs/subagents) |
| GitHub Copilot | `.github/agents/*.agent.md` or `*.md` | `~/.copilot/agents/` | header with `description`; `name` optional | [create](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/create-custom-agents-for-cli), [fields](https://docs.github.com/en/copilot/reference/custom-agents-configuration) |
| OpenCode | `.opencode/agents/**/*.md` | `~/.config/opencode/agents/` | header; no `name`: the path, as `team/reviewer` | [agents](https://opencode.ai/docs/agents/) |

Not read: agents defined inside a settings file (`config.toml`, `opencode.json`), built-in agents, plugin or organisation agents of these tools, folders moved by `CODEX_HOME`, `COPILOT_HOME`, `XDG_CONFIG_HOME` or a like setting, subfolders except OpenCode's, and more than 200 files in a folder. Grok Build's desktop app (formerly Cursor) also uses agents in `.claude/agents`; they sit here once, as Claude Code's. Where a tool lets one definition override another of the same name, the office shows both. Other coding tools' agent folders were not looked up.

A person from another tool is marked with it, as `reviewer (Cursor)`. When two tools have one name, both sit, and Claude Code's is marked too.

**Work seen:** an agent file's desk is lit only by Claude Code's and Codex's records. A Codex agent lights when a Codex helper for this project has its name as its role (assumed from how Codex names its custom agents and records a helper's role; not seen in a real run). Everyone else with an agent file is "Can't tell right now", never idle or finished. The other tools themselves get desks another way: see "Other tools at work".

## Agents that run somewhere else

An automation, a phone agent or a help desk bot has no file here. Write it into `<project>/.office/business.json` (make the file if it is not there):

1. Add a list called `others`.
2. For each agent give `name`, `what` it does, and `where` it runs. `room` is optional; without it the words in `what` choose the room.
3. Save. The page follows within a few seconds.

        {
          "others": [
            { "name": "Night line", "what": "Answers calls after hours", "where": "our phone provider" },
            { "name": "Desk bot", "what": "Sorts new tickets", "where": "the help desk", "room": "Research" }
          ]
        }

At most 40. This office never sees them work: they are always "Can't tell right now", and their card says where they run.

## Where your agents come from

When agents from another tool or `others` exist, the panel "Your agents" has a button, "Where your agents come from". It lists each source, how many were found, what is read of it, whether its work can be seen, and a Hide button. Hidden sources are kept in `.office/settings.json`.

## Records of other tools, not read

- Cursor: its hooks documentation gives a `transcript_path` to the conversation file, empty if transcripts are off ([hooks](https://cursor.com/docs/hooks)); where the file is kept and what is in it was not found there. Not read.
- Antigravity: its hooks documentation says a conversation log is kept at `<app_data_dir>/brain/<conversationId>/.system_generated/logs/transcript.jsonl`, under `~/.gemini/` ([hooks](https://antigravity.google/docs/hooks)). Not read.

## Rooms and people

![The office screen with a floor of rooms and a list of who is running. Agents start one after another, one finishes and gets a tick, the main session asks a question and "Needs you" appears, then the builder's card opens beside its desk and closes again.](../docs/gifs/work.gif)

The real office, with a made-up small business and made-up records. Time is sped up.

One office for each kind of agent. Up to nine stand as ever; with more, a ring forms round them, then four wings, and past 64 further floors stand beside the first. `node bin/plans.mjs` opens a page on your computer that adds one office at a time, from 1 to 500, with made-up offices. A table of agents (`TEAM.md`) with "Works as" filled in seats all who work as one role in one office, and the card names the specialty and whom it reports to. An agent's room is suggested from what its file says it does: Lead, Planning, Building, Checking, Writing, Research, Design, Money, Auditing. Everyone in a room looks alike and has a number. Above 12 agents (or the number under "Your limits"), the project's own are always seated, those from your home folder only if they worked in this project in the last 30 days; the rest are listed, with "Seat everyone". Once the number has been worked out from 5 days of work (see "Your limits"), it is also the most seated, except that the project's own all keep a desk while there are 40 or fewer of them. A plugin's agents are listed as "from" the plugin and are seated like those of your home folder. A plugin that is switched off gives nobody. Plugins switched on by a managed (company) setting or a command line flag, agents declared only in a marketplace's list, and plugins kept outside `~/.claude/plugins/` are not shown. Two agents with one name both sit, marked by where they come from; records go to the project's one. Someone who is doing nothing leaves an empty chair, except in the first 10 minutes after the welcome.

**New here.** Once the welcome has opened the office, an agent whose room nobody has said already has a desk, and the side panel also lists it under "New here": the room it was put in and why, for the first five, and how many more there are. It waits there for your word. Tell your agent "keep them there", or "put <name> in the <room> room", or answer yourself:

    node bin/newcomers.mjs <project>                  # who is waiting, and the room names
    node bin/newcomers.mjs <project> <agent> writing  # give one a room
    node bin/newcomers.mjs <project> all keep         # leave everyone listed where they are

A room also counts as said when `business.json` or a filled "Works as" in `TEAM.md` names it, or when you move the agent on the welcome page.

    node bin/set.mjs <project> name "My office"
    node bin/set.mjs <project> room <agent> writing
    node bin/set.mjs <project> seat all
    node bin/look.mjs <project> <agent> style=bun hair=#9a9aa0 glasses=true
    node bin/look.mjs <project> <agent> roll
    node bin/look.mjs <project> <agent> undo

On the page, click a person for their card, then "Change look" or "Undo".

By keyboard: Tab to a row, a room or a person on the floor and press Enter. In a room, Tab goes through its people in the order of their numbers. A room opens as the list of who is in it. Tab stays inside an open card; Escape or Close returns to where you were. Devices takes the keyboard into its box and gives it back when closed. A key held down on a button presses it once, the zoom buttons aside. When a new device asks to connect, the next Tab goes to the question; it never moves the keyboard by itself.

In a small or enlarged window: below 1200 pixels wide the Done today strip stands in rows and may need scrolling to reach all its buttons; on a short, narrow one (640 by 400, or a common screen at 200 percent) most of them do, and much of the floor is behind the bar, the strip and the panel. A screen reader is told how many questions wait, not their words: when one question takes the place of another and the count stays the same, nothing is said, so open the panel to read it. It announces the floor as a picture holding buttons. Not tried: a real screen reader, Firefox, Safari, a real phone.

## The week's limit

Only Claude Code's status line is given the week's limit figure. So the office can show it only if you turn that on, and only where you have no status line. Say to Claude "show my week's limit in the office": Claude tells you what would change and asks you before it runs the command with `on`. The command itself asks nothing. By hand: `node bin/week.mjs <project>` says what it would do, `on` does it at once, `off` takes it back. If you added something of your own to the status line since, such as `padding`, `off` keeps it and puts a command that prints nothing in place of ours. A settings file that is read-only, or a link that leads nowhere, is said and left as it is.

"On" changes one file, your own Claude settings, and adds a status line that runs a small script. The script writes the week's figure and the 5-hour figure into `rulestop/week/week.json` beside those settings, and prints nothing. No project is read or written. The office shows each figure with the time it was reported. A figure that was not read is not shown, never as 0, and one from a window that has started again is not shown either.

A project with a status line of its own does not report. If you already have a status line it is left as it is, and nothing is offered.

## When a chat gets full

For each chat open on this project, the office reads from its record how many tokens it holds. Past your number (`window_tokens` of the handover pack, 150,000 unless you set another; 0 switches this off), Alfred at the front desk says "Your chat is getting full". His card says which chat, how full, whether the handover note is written, and what to do now.

It says written, and that you can type `/clear`, only when that chat's own record shows its write of the note succeeded after it got full, and the file's time fits that write. A note changed by another chat, by you or by a shell command gets "I can't tell whether its note is written". A chat that has taken more than three steps since its note is told to write it again. A chat counts as open only when its process is the one that started it; away from Linux the office asks the system when that process began.

With the handover pack off, the card gives the line that switches it on, and says what the line adds to a project that was never set up. After a `/clear` it says whether the new chat got its next step or was shown the open notes, or that it can't tell, and names the note to read.

The office clears nothing. For a chat that runs in the cloud, and only where the office reads that chat's record, the card gives the line `claude -p "/clear" --cloud <id>` for your Claude to run when you say so ([Claude Code on the web](https://code.claude.com/docs/en/claude-code-on-the-web)). A chat on your computer you clear yourself, by typing `/clear` in it. A cloud chat's record is not on your computer, so an office there does not see how full it is. Codex chats are not covered.

## Signs over people's heads

| State | What you see |
| --- | --- |
| Needs you | a sign "Needs you" (diamond) over your main session, an amber screen, and the count first on top |
| Stopped by an error | a sign with those words (octagon), a red screen |
| Stopped by you | "Stopped" (square), a grey screen |
| Silent | "Silent" (triangle), an orange screen |
| Just finished | "Finished" (check mark) over the empty desk, a green screen, for about three minutes |
| Calmly at work | no sign |

A sign carries the person's name and their state, as "builder: stopped by an error". Where a sign cannot stand clearly above its person, the room's become one, "2 need a look", which opens the list of who is in the room. The floor fills the window: drag it to move, use the mouse wheel or + and − to come closer. Click a person, a sign, or a line under "Needs you" or "Stopped": the floor moves in on them and their card stands beside them with the reason. Escape or Close goes back. With reduced motion there is no glide.

"Notify me", off until you switch it on, asks your browser to show a notice when someone starts needing you, or work is stuck, and the page is not in front. It says only that someone needs you or that work is stuck.

On a phone the notice goes through a small service worker of the office's own, served from the same address. It is the same worker that keeps the page for [no connection](#on-your-home-screen-and-without-a-connection); switching notices off leaves it in place. What does not arrive: anything while the page is closed, or after the phone has paused it; anything at a plain http address other than the computer's own (so none through ZeroTier or WireGuard); and, in an iPhone or iPad browser, anything at all, because it gives notices only to a page [on the home screen](#on-your-home-screen-and-without-a-connection). This was not tried on a real phone.

## Fit it to your business

One optional file, `<project>/.office/business.json`, sets the office. Without it nothing changes.

1. In a terminal, go into the `office` folder.
2. Copy an example in: `node bin/example.mjs <project> plumbing` (or `online-shop`, `law-office`, `software-team`). It does not write over your file; add `--replace` if you want that.
3. Open `<project>/.office/business.json` in a text editor, change what you like and save. The page follows within a few seconds.

Every part may be left out:

    {
      "name": "Our office",
      "rooms": [
        { "name": "Front desk" },
        { "name": "Billing", "words": ["invoice", "payment"] },
        { "name": "Everyone else" }
      ],
      "agents": { "bookkeeper": "Billing" },
      "panels": { "done": false },
      "seats": 20
    }

- `rooms`: as many as you like (up to 500). An agent goes to the room whose word comes first in its file's description (`invoice` also finds `invoices`). No word found: the last room. Your main session sits in the first. A room shows when someone is in it.
- `agents`: puts one agent, by its name, in a room, whatever the words say.
- `panels`: `needs`, `running`, `silent`, `listed`, `done`, `stopped`; `false` hides one.
- `seats`: the most agents seated. Those at work sit first. Your main session and helpers with no agent file are not counted.
- `limits`: the numbers under "Your limits", below.

A value that is wrong is named in a sentence on the page and left out; the rest still works.

**Which one wins:** `business.json` wins over `bin/set.mjs`. `set.mjs` still works for anything the file does not say (it saves to `.office/settings.json`), and refuses to set a name or an agent's room that the file already sets.

## Your limits

The office goes by a few fixed numbers. Some follow your own agents. Press **Your limits**, under the panels, to see each one, its number now and where it comes from.

1. Run your agents as usual. The office reads only the times in their records of the last 30 days. No model is asked and nothing is sent.
2. After 5 finished jobs, an agent that is usually quiet for long gets longer numbers: it is called quiet after its usual longest pause, and silent after twice that. "Usual" is the middle one of its jobs. It is never less than 5 min for quiet and 20 min for silent, and never more than 60 min and 2 hours, so a dead one is still noticed.
3. After 5 days with work, the number seated follows a busy day: the most Claude Code and Codex helpers at work at once, on a day that four in five are no busier than. It stays between 12 and 40, and moves only by a quarter or more. Those at work sit first. It never lists an agent of the project itself while there are 40 or fewer of them. "Seat everyone" still seats everyone. The last number is kept in `.office/limits.json`.
4. With fewer jobs or days, the standard numbers are used: two odd ones would decide the answer.
   The office opens before past jobs have been read: they are read newest first, a few at a time, and "Your limits" says so while it lasts. Of a job that is over, only its times are kept, in `.office/past.json`, so that the next start does not read it again.

5. To set a number yourself, add `limits` to `<project>/.office/business.json`. Any part may be left out:

       { "limits": { "quietMinutes": 10, "silentMinutes": 45, "givenUpHours": 8, "seats": 24, "seenDays": 30, "panelLines": 3 } }

   Each is a whole number: quiet 1 to 120, silent 5 to 720, given up 1 to 24, seats 1 to 200, seen 1 to 365, lines 1 to 10. Quiet has to be less than silent, and silent less than given up. A number you set applies to every agent. `seats` outside `limits` wins over the one inside.

**Assumed, not measured:** the standard numbers (5 min, 20 min, 6 hours, 12 seats, 30 days, 3 lines), the 60 min and 2 hour ceilings, the 5 jobs and 5 days, the 40 the floor holds (looked at with 60 made-up agents, not with real ones), a gap of over 2 hours meaning the job was taken up again, and a record over 16 MB not being learned from. Codex's records are kept for 30 days here, so a longer `seenDays` does not reach further for Codex agents, and Codex agents are never called quiet or silent.

## Voices, music and what else you can add

The office can speak a short line when a job finishes or when your main session needs you, and play one piece of music. Both are off until you press the button, which shows once you have put your own files in `<project>/.office/`. No voice, music or sound file is included: they are yours to choose, and the licence for them is yours. Your computer's own voice is free. Four pages, each for your coding agent to follow:

A building going up can be heard too: put your own file in `<project>/.office/voices/building.mp3` (or `.wav`, `.ogg`). The sound is named `building`; the other names, for floors and the lift, are in [Sounds for a building](../docs/building-sounds.md). The office comes with no sound file.

- [My voices](kit/my-voices.md)
- [My music](kit/my-music.md)
- [A reader for a tool the office does not know](kit/a-reader.md)
- [My trade](kit/my-trade.md)

## What the page cannot see

- Permission questions: when Claude Code waits for you to allow a command, the page does not show it.
- Which agent of another tool is at work, or anything done on a platform where Rulestop is not connected. See "Other tools at work". Codex's limits are under "Codex" above.
- Windows and Linux: its tests passed there on an earlier version, on GitHub's computers (23 December 2026). Nobody has worked with it there yet.

## What the words mean

Working: the record changed in the last 2 minutes, or the session is open and the job has not ended. Quiet for N min: open, no word for 5 minutes or more. Silent: open, no word for 20 minutes. Both are longer for an agent that is usually quiet (see "Your limits"). Can't tell right now: the records do not say, for example a session closed in the middle of a step. Finished: the record shows the job ended with a written answer. It does not say the work is good. Finished, one step was refused: a rule or you said no to a step on the way, even if later steps worked. A command that ended with an error is not counted as a refusal. Needs you: Claude Code asked a question or has a plan waiting. Stopped, or Stopped by an error: the last entry says the turn was interrupted or ended in an API error; it works again with the next entry.

## Tests

    node --test

## Not tested

The cards that fill themselves were tried with two made-up companies and never with a real project's notes; Codex's token counts and its limit only with made-up records, and the limit's form was not checked against a real one. The welcome: the loop was tried only with `claude -p` and Haiku in a made-up project, not in an interactive session, not installed as a plugin, and not with a message typed in the chat while it waits. A working day on Windows or Linux (only the tests ran there), any real agent file of Codex, Cursor's file layout, GitHub Copilot or OpenCode (only made-up files in the documented form were tried), Codex itself (the Codex reader was tried on made-up records only, written to match its source; the one real record at hand was in an older format), the phone with a real Tailscale network and a real phone (tried only with a stand-in for `tailscale serve`, built from Tailscale's public source, in headless Chromium on one computer), Claude Code versions other than 2.1.354, very long project paths, `CLAUDE_CONFIG_DIR`, a plugin agent at work while the page was watched (the name form `plugin:name` was seen in one real record; the page was not watched during such a run), browsers other than headless Chromium, a real ZeroTier or WireGuard network, a real SSH tunnel or cable. Sound was tried with a stand-in for the browser's voice and silent files: nothing was heard by a person, and no real system voice was tried. The kit's prompts were not run in any coding agent.

Claude Code's record format is its own and is not a promise from them.

The office is under the MIT License (`LICENSE`). The font is Archivo, under the SIL Open Font License (`assets/OFL-Archivo.txt`).
