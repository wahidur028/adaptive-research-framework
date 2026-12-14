# ARF for Linux

Install Python 3.11 or newer. If Claude Code is present, installation also registers its ARF plugin. Add `--no-register` to skip that integration.

Extract the whole archive. Open Terminal in the folder containing this file.
Run the check first. Continue only if `ready_to_install` is true.

```text
sh ./install-linux.sh --check
sh ./install-linux.sh
```

Keep the console open while using the browser. You can install without opening
the page by adding `--no-page`. To open ARF again, use Research Framework or run

```text
"$HOME/.local/bin/arf" app
```

On first launch, choose a provider and model in **Settings**. No model is selected for you.
See [Desktop setup](docs/DESKTOP.md) for provider requirements and validation limits.
See [Start here](START_HERE.md) for your first study.
