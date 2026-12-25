use std::env;
use std::fs;
use zed_extension_api::{self as zed, settings::LspSettings, LanguageServerId, Result, Worktree};

const LSP_SCRIPT: &str = include_str!("../lsp/better_align_lsp.py");
const LSP_SCRIPT_FILENAME: &str = "better_align_lsp.py";

struct BetterAlignExtension;

impl BetterAlignExtension {
    fn ensure_lsp_script() -> Result<String> {
        let needs_write = match fs::read_to_string(LSP_SCRIPT_FILENAME) {
            Ok(existing) => existing != LSP_SCRIPT,
            Err(_) => true,
        };
        if needs_write {
            fs::write(LSP_SCRIPT_FILENAME, LSP_SCRIPT)
                .map_err(|e| format!("failed to write {LSP_SCRIPT_FILENAME}: {e}"))?;
        }

        let current_dir = env::current_dir()
            .map_err(|e| format!("failed to resolve extension work dir: {e}"))?;
        let mut path = current_dir.join(LSP_SCRIPT_FILENAME).to_string_lossy().to_string();

        // Normalize WASI Windows drive prefix (e.g. "/C:/..." -> "C:/...")
        if path.starts_with('/') && path.as_bytes().get(2) == Some(&b':') {
            path.remove(0);
        }

        Ok(path)
    }
}

impl zed::Extension for BetterAlignExtension {
    fn new() -> Self {
        Self
    }

    fn language_server_command(
        &mut self,
        language_server_id: &LanguageServerId,
        worktree: &Worktree,
    ) -> Result<zed::Command> {
        let lsp_settings = LspSettings::for_worktree(language_server_id.as_ref(), worktree).ok();

        if let Some(binary) = lsp_settings.as_ref().and_then(|s| s.binary.as_ref()) {
            if let Some(custom_path) = binary.path.as_ref() {
                return Ok(zed::Command {
                    command: custom_path.clone(),
                    args: binary.arguments.clone().unwrap_or_default(),
                    env: worktree.shell_env(),
                });
            }
        }

        if let Some(standalone) = worktree.which("better-align-lsp") {
            return Ok(zed::Command {
                command: standalone,
                args: lsp_settings
                    .as_ref()
                    .and_then(|s| s.binary.as_ref())
                    .and_then(|b| b.arguments.clone())
                    .unwrap_or_default(),
                env: worktree.shell_env(),
            });
        }

        let python = worktree
            .which("python3")
            .or_else(|| worktree.which("python"))
            .ok_or_else(|| {
                "python3 was not found in PATH. Install Python 3 or configure lsp.better-align-lsp.binary.path".to_string()
            })?;

        let script_path = Self::ensure_lsp_script()?;

        Ok(zed::Command {
            command: python,
            args: vec![script_path],
            env: worktree.shell_env(),
        })
    }

    fn language_server_initialization_options(
        &mut self,
        language_server_id: &LanguageServerId,
        worktree: &Worktree,
    ) -> Result<Option<zed::serde_json::Value>> {
        let settings = LspSettings::for_worktree(language_server_id.as_ref(), worktree)
            .ok()
            .and_then(|s| s.initialization_options.or(s.settings));
        Ok(settings)
    }

    fn language_server_workspace_configuration(
        &mut self,
        language_server_id: &LanguageServerId,
        worktree: &Worktree,
    ) -> Result<Option<zed::serde_json::Value>> {
        let settings = LspSettings::for_worktree(language_server_id.as_ref(), worktree)
            .ok()
            .and_then(|s| s.settings);
        Ok(settings)
    }
}

zed::register_extension!(BetterAlignExtension);
