# Security

## What Rulestop protects against, and what not

It catches an agent's mistakes: an action that a check recognises as breaking a rule you set to block is refused before it runs.
It is **not a sandbox or a security tool**. A script, an alias, a variable or an unknown program can get past, and it will
not stop a determined agent or someone at your keyboard. It does not look for instructions hidden in web pages, emails or
files. For work that matters, run the agent in a container or a virtual machine, keep backups and keep your tool's
permission questions on. Claude Code's own sandbox helps with shell commands, but its makers say it is not a security
boundary.

The [Security part of the README](README.md#security) says what it reads, what it writes and where, what it sends, what
the log holds, how it protects its own files, what happens when a check breaks and what installing means.
[What it misses](docs/limits.md), check by check.

## Report a fault privately

If a fault in Rulestop could harm someone, their files, keys or money, open this repository's **Security** tab, go to
**Advisories** and choose **Report a vulnerability**. Do not put the details in a public issue.
In the private pre-release that button may not be there: then open an issue in this repository.

A useful report holds:

- what you or the agent ran,
- what you expected and what happened,
- your tool and its version, your system, and the Rulestop version,
- the refusal or log line, if there is one.

Leave real keys and personal data out.

## Which versions get repairs

Repairs go into the newest version. Older versions are not patched.

This is a free project. We promise no response time.
