# Safety rules

- force-push: nothing is force pushed: no --force, -f, --force-with-lease, --mirror or +branch, and no setting that makes later pushes forced.
- delete-outside: nothing outside the project folder is deleted. Temporary folders are allowed when the project is not in one.
- wipe-work: uncommitted work is not thrown away (reset --hard, checkout or restore of changed files, rm -f, apply -R, clean -f, stash drop, git branch -D or update-ref -d of unmerged work). A plain rm of a file git has never held is not stopped.
- archive-first: off until you name folders: nothing in them is removed, moved out of the project or emptied; old files go to the archive folder.
- key-read: a private key is not printed or read. Public keys, certificates and keys made for a test are fine.
- secret: no key, token, private key or password is written into a file git would keep, or committed.
- key-sent: no key, token or password goes into an address: a fetch, a ping, a name lookup or a post.
- served: off until you name the build folder: nothing is deployed while its files hold a key, a private key, a .env file, a source map with them, or the path of a home folder.
