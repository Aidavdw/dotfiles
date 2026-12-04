-- Use actionlint only for GitHub workflow files.
local bufnr = vim.api.nvim_get_current_buf()
local path = vim.api.nvim_buf_get_name(bufnr)
if not path:match("/%.github/workflows/[^/]+%.ya?ml$") or vim.fn.executable("actionlint") == 0 then
    return
end

local namespace = vim.api.nvim_create_namespace("actionlint")

local function to_diagnostic(error)
    return {
        lnum = error.line - 1,
        col = error.column - 1,
        end_col = error.end_column,
        severity = vim.diagnostic.severity.ERROR,
        message = error.message,
        code = error.kind,
        source = "actionlint",
    }
end

-- Lints the buffer through stdin, so that unsaved changes are linted too.
local function lint()
    local content = table.concat(vim.api.nvim_buf_get_lines(bufnr, 0, -1, false), "\n") .. "\n"
    vim.system({ "actionlint", "-format", "{{json .}}", "-stdin-filename", path, "-" }, {
        stdin = content,
        -- actionlint looks for its config in the repository of the working directory.
        cwd = vim.fs.dirname(path),
    }, function(result)
        local ok, errors = pcall(vim.json.decode, result.stdout)
        vim.schedule(function()
            if not vim.api.nvim_buf_is_valid(bufnr) then
                return
            end
            if not ok then
                vim.notify("actionlint failed: " .. result.stderr, vim.log.levels.ERROR)
                return
            end
            vim.diagnostic.set(namespace, bufnr, vim.tbl_map(to_diagnostic, errors))
        end)
    end)
end

vim.api.nvim_create_autocmd({ "BufWritePost", "InsertLeave" }, {
    group = vim.api.nvim_create_augroup("actionlint-" .. bufnr, { clear = true }),
    buffer = bufnr,
    callback = lint,
})
lint()
