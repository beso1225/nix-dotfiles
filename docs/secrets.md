# Run commands with API keys from 1Password

Use 1Password for new API keys. Keep existing credentials and authentication
settings as they are, including the `JEV_API_KEY` loaded from
`~/.config/jotworthy/env`.

## Set up the CLI

1. From the dotfiles repository, run `pkf run switch` to install the
   [`1password-cli` cask](https://formulae.brew.sh/cask/1password-cli) and
   register `oprun` with zsh. Continue to manage the desktop app separately.
2. Run `pkf run chezmoi-apply` to install the function and sample, then open a
   new zsh session. Run `op --version` and `whence -v oprun` to check both.
3. Open and unlock 1Password. In **Settings > Developer**, turn on
   **Integrate with 1Password CLI**. Approve access in the desktop app when
   the CLI prompts. See the [desktop app integration guide](https://www.1password.dev/cli/app-integration).

## Add a profile

1. In 1Password, create an [API Credential item](https://support.1password.com/item-categories/)
   in your chosen vault. Give it a service name and save the new key in its
   **credential** field.
2. Open the saved item's credential field menu and choose **Copy Secret
   Reference**. The copied value starts with `op://`.
   See [Get secret references](https://www.1password.dev/cli/secret-reference-syntax#with-the-1password-desktop-app).
3. Create `~/.config/op-env/<profile>.env`. Use a letter or digit first, then
   letters, digits, underscores, or hyphens. Use one `VARIABLE=op://...` entry
   per key. The following example uses placeholders for the vault and item.

   ```dotenv
   OPENROUTER_API_KEY=op://ExampleVault/ExampleItem/credential
   ```

Keep personal references in the local profile. To manage a profile with
chezmoi, add the file under `chezmoi/dot_config/op-env/` and apply it. Review
vault and item names or identifiers before publishing the file. New profiles
require no changes to Nix or zsh.

## Run a command with a profile

```sh
oprun openrouter python main.py
```

`oprun` passes the profile file to `op run`. The CLI resolves the references
at execution time and passes the values to the child command's environment.
Run this check to confirm that the child receives a nonempty key without
printing the value.

```sh
oprun openrouter /bin/sh -c 'test -n "${OPENROUTER_API_KEY:-}"'
```

Exit status `0` means the check passed. See the [`op run` reference](https://www.1password.dev/cli/reference/commands/run).

## Run a project command with its own references

Create a `.env.op` file in the project with the same `VARIABLE=op://...` format.
Run the command from the project directory.

```sh
op run --env-file=.env.op -- python main.py
```

## Keep key values in 1Password

Keep only secret references in profile files and `.env.op`. Keep plaintext
keys out of dotfiles, project files, shell commands and logs, and Nix inputs,
including Home Manager templates. Nix inputs can be copied into the Nix store.
Review changes before committing to this public repository. Keep `op run`'s
default output masking enabled, and avoid printing the environment or logging
key values from the child command.
