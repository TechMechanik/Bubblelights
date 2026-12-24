# How Bubblelights was built

**OpenAI Codex generated the original Bubblelights code under Eric Stoddard’s direction.** This disclosure covers the project through v1.0.1.

## Eric’s role

Eric started with a question. Could his desktop lights flash a particular color when someone sent him a message? After confirming that software could change the lights on his PC, he expanded the idea to cover different people and group chats.

He chose the features, including a GNOME editor, pattern previews and a searchable BlueBubbles directory. He also chose to distribute a Debian package and release the project under the MIT License.

## What Codex generated

Codex wrote the Python notification listener, lighting controls, GNOME editor and local directory reader. It also generated the automated tests, service and device permission files, Debian build script and documentation, including this disclosure.

Codex used Eric’s configured Git identity to commit changes at his direction. The author name on those commits does not mean Eric personally wrote the code.

## What was tested

Eric confirmed that the desktop lights changed color on his hardware. Codex ran the automated tests, exercised notification matching with synthetic messages on an isolated bus, and checked the generated package. For v1.0.1, the installation check used an APT simulation and tests against extracted files. It did not include a full installation on a clean machine.

## Contributing

Bug reports, code reviews and patches are welcome. If you find a problem, include the Bubblelights version, controller model and steps to reproduce it. Replace real names and message details with fictional examples.

[Back to the README](README.md) · [MIT License](LICENSE)
