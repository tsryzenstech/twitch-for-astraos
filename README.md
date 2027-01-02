<img src="app/icon.png" width="96" alt="">

# Twitch (for astraOS)

Twitch on [astraOS](https://github.com/tnuproject/astraos), drawn by astraOS itself: an app in Lyra with
**Bubble Motion**, no web page and no browser inside.

> **Not affiliated with Twitch Interactive, Inc.** This is an unofficial app. Twitch Interactive, Inc. neither made,
> approves nor supports it. Twitch and its logo are trademarks of Twitch Interactive, Inc.; they are used here only to
> say which service the app shows.

## What it does

- **Live channels** by language and category, recordings with their chapters, clips; up to 1080p60, or the sound alone.
- **The chat** beside the picture, with badges, emotes and those of 7TV and BetterTTV. Reading needs no account.
- **Following without an account**: the channels are kept on this computer, and the app says so when one goes live.
- A small player in the corner while you go on looking around, a small window of its own, full screen with the chat.

## Signing in (optional)

Only writing in the chat needs an account, and for that Twitch wants a number for the app. Whoever builds the app gets
one for nothing at [dev.twitch.tv/console](https://dev.twitch.tv/console/apps) (client type **Public**, redirect address
`http://localhost`) and puts it into `app/bin/api.json`:

    {"client_id": "…"}

The sign-in itself happens on the page of Twitch with a code; the app never sees a password.

## Good to know

- Without an account the app asks for what www.twitch.tv gives to every visitor. Twitch does not describe that way for
  other apps and can change it without a word.
- Advertising that Twitch puts into the picture is shown as it comes. The app takes nothing out.
- Subscribing, Bits and going live work only on the site.

## On phones

The phone version is written in Lyra too (`app/phone/src`): live channels, categories, search, channels one follows. Video and
chat are **Twitch's own player and chat for other sites and apps**, with everything that belongs to them.
There [ExoPlayer](https://developer.android.com/media/media3) (AndroidX Media3, Apache-2.0) plays, as part of the player that astraOS
puts around the app.

Since 1.2: what a channel plans (Schedule), going on with a recording one began, more of a channel below a recording or a clip,
the last searches, and channels or categories that are not to be shown.

Since 1.3 one can sign in, on the page of Twitch itself within the app: then the channels and categories one follows there come
here, and one can write in the chat. Subscribing, following on Twitch, drops, notices and the place for those who stream are pages
of Twitch in the app. The app never sees the password.

## Links

Addresses of `twitch.tv` that are tapped in another app open here: a channel, a recording, a clip.

## Building

    bash pack.sh OUT.apkg KEY

makes the package with the tool `apkg` of astraOS. There is nothing to compile.

## Licence

GNU GPL, version 3 or later. The icon belongs to Twitch Interactive, Inc. and is not covered by it.
