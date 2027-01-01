# The weather of your place

You choose on the welcome page, or later under "The sky" in the office.
Weather is a switch of its own, and nothing is sent until it is on.

![The welcome question on a wide screen](office-weather-welcome-1440.png)

![The welcome question on a phone-sized screen](office-weather-welcome-390.png)

## What the sky shows

The sky is the forecast for this hour for the map square of your rounded place.

Temperature and wind come from the nearest station within ten miles that has them.

A station within ten miles that saw rain, snow, fog or thunder in the last 40 minutes wins over the forecast.

No station further off speaks for anything.

With no station that near, the temperature and wind are the forecast's, and the card says so.

At most the six nearest of those stations are asked.

The card names your place first, then in small where it was measured, how far off and when.

A station is often an airfield. Distances are counted from your rounded place, so they are rough.

## Off

Used for: nothing; the sky goes by this computer's clock.

Sent: nothing.

Kept: your answer, no, and the Claude FM switch, in .office/settings.json.

Your old place is deleted at once, with the last weather reading and spare copies.

Not recorded: any earlier place.

## A big city near me

A state or country you type is looked up in a list inside the office, and you pick one of its largest cities.

Used for: your sun, moon and stars, and the weather if you switch it on.

Sent: nothing until the Weather switch is on.

Then, while the office runs, every 15 minutes the US National Weather Service (api.weather.gov) is asked about your place, rounded to a tenth of a degree (about seven miles), with the program name rulestop-office.

It is asked directly, so it also sees your internet address.

The city's name is not sent.

The weather covers the United States only.

Kept: the city's name, its rounded place and your switches in .office/settings.json, and the last weather reading, with that place, in .office/weather.json.

Not recorded: what you type to search, and any earlier place.

A new choice or Off deletes the old place at once.

## My zip code or town

The town you type is looked up in a list inside the office: towns of the United States with 1,000 people or more, and cities of 100,000 or more elsewhere.

Zip codes are not known yet.

Used for: your sun, moon and stars, and the weather if you switch it on.

Sent: nothing until the Weather switch is on.

Then, while the office runs, every 15 minutes the US National Weather Service (api.weather.gov) is asked about your place, rounded to a tenth of a degree (about seven miles), with the program name rulestop-office.

It is asked directly, so it also sees your internet address.

The city's name is not sent.

The weather covers the United States only.

Kept: the city's name, its rounded place and your switches in .office/settings.json, and the last weather reading, with that place, in .office/weather.json.

Not recorded: what you type to search, and any earlier place.

A new choice or Off deletes the old place at once.

## Other ways

These have the same use, sending and files, with no city name: your numbers are rounded to a tenth of a degree before they are kept.

Your browser is asked where you are only after you press its button.

## Changing it later

To change your place, open "The sky" and press Change.

If the Weather switch is already on, a new place is asked about at once.

![The settings on a wide screen](office-weather-settings-1440.png)

![The settings on a phone-sized screen](office-weather-settings-390.png)
