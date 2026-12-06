return {
    -- Autoformat
    "stevearc/conform.nvim",
    event = { "BufWritePre" },
    cmd = { "ConformInfo" },
    keys = {
        {
            -- Probably not used as much, since autoformat on save. Still nice to have as a backup.
            "<leader>ef",
            function()
                require("conform").format({ async = true, lsp_format = "fallback" })
            end,
            mode = "",
            desc = "[E]dit: auto[F]ormat",
        },
        {
            "<leader>eF",
            function()
                vim.b.disable_autoformat = not vim.b.disable_autoformat
                if vim.b.disable_autoformat then
                    vim.notify("Autoformat on save disabled for this buffer", vim.log.levels.INFO)
                else
                    vim.notify("Autoformat on save enabled for this buffer", vim.log.levels.INFO)
                end
            end,
            desc = "Toggle auto-format on save",
        },
    },
    -- This will provide type hinting with LuaLS
    ---@module "conform"
    ---@type conform.setupOpts
    opts = {
        notify_on_error = true,
        format_on_save = function(bufnr)
            -- Check if a variable is set for this specific buffer to *NOT* apply autoformatting.
            -- In doing so, we can opt-out of autoformatting.
            -- Note that this resets on every time you load the file, but it's a rare enough occurrence that this should be pretty alright
            -- taken from https://github.com/stevearc/conform.nvim/blob/master/doc/recipes.md#command-to-toggle-format-on-save
            if vim.b[bufnr].disable_autoformat then
                return nil
            end

            -- Disable "format_on_save lsp_fallback" for languages that don't
            -- have a well standardized coding style. You can add additional
            -- languages here or re-enable it for the disabled ones.
            local disable_filetypes = { c = true, cpp = true }
            if disable_filetypes[vim.bo[bufnr].filetype] then
                return nil
            else
                return {
                    timeout_ms = 500,
                    lsp_format = "fallback",
                }
            end
        end,
        formatters_by_ft = {
            -- Rust etc. are already done by LSP.
            lua = { "stylua" },
            yaml = { "yamlfmt" },
            sh = { "shfmt" },
            -- dprint uses the global config at ~/.config/dprint, or a project's dprint.json if present.
            json = { "dprint" },
            jsonc = { "dprint" },
            tex = { "tex-fmt" },
            -- python needs to explicitly use ruff.
            -- We cannot fall back to lsp, because we have two LSPs attached to python (ruff, ty).
            -- Order matters: fix lints, then format, then sort imports.
            python = { "ruff_fix", "ruff_format", "ruff_organize_imports" },
            --
            -- You can use 'stop_after_first' to run the first available formatter from the list
            -- javascript = { "prettierd", "prettier", stop_after_first = true },
        },
        -- Configuration of formatters
        formatters = {
            stylua = {
                -- Use append_anrgs instead of "args" as that will delete existing args.
                append_args = {
                    "--indent-type",
                    "Spaces",
                },
            },
            yamlfmt = {
                -- yamlfmt stops parsing flags at the trailing "-" (stdin), so these must come before it.
                prepend_args = { "-formatter", "retain_line_breaks_single=true" },
            },
        },
    },
}
