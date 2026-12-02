local function origin_base_from(rev, branch)
    -- "Created from HEAD" and "reset: moving to HEAD~2" name no other branch.
    if not rev or rev:match("^HEAD") or rev:match("^@") then
        return nil
    end
    local sha = vim.trim(vim.fn.system({ "git", "rev-parse", "--verify", "--quiet", rev .. "^{commit}" }))
    if vim.v.shell_error ~= 0 then
        return nil
    end

    -- The branches that contain `sha` may have moved on since, and may even have taken in some of our commits.
    -- The base is therefore the newest commit we share with any of them.
    local others = {}
    local refs =
        vim.fn.systemlist({ "git", "for-each-ref", "--contains", sha, "--format=%(refname)", "refs/heads", "refs/remotes" })
    for _, ref in ipairs(refs) do
        if ref ~= "refs/heads/" .. branch and not vim.endswith(ref, "/" .. branch) then
            table.insert(others, ref)
        end
    end
    -- Only our own commits are on no other branch, such as the target of a `rebase -i HEAD~2`.
    if #others == 0 then
        return nil
    end
    local base = vim.trim(vim.fn.system(vim.list_extend({ "git", "merge-base", "HEAD" }, others)))
    return vim.v.shell_error == 0 and base or nil
end

-- Git does not store where a branch came from,
-- so read it from the reflog (which expires after 90 days by default).
local function origin_base()
    local branch = vim.trim(vim.fn.system({ "git", "branch", "--show-current" }))
    if vim.v.shell_error ~= 0 or branch == "" then
        return nil
    end

    -- Newest first, so a later rebase or reset wins over the branch's creation.
    local entries = vim.fn.systemlist({ "git", "reflog", "show", "--format=%gs", "refs/heads/" .. branch })
    for _, entry in ipairs(entries) do
        local base = origin_base_from(
            entry:match("^rebase.- %(finish%): .- onto (%x+)$")
                or entry:match("^reset: moving to (.+)$")
                or entry:match("^branch: Created from (.+)$")
                or entry:match("^branch: Reset to (.+)$"),
            branch
        )
        if base then
            return base
        end
    end

    -- `git switch -c` logs "Created from HEAD", so find the branch we switched away from.
    local moves = vim.fn.systemlist({ "git", "reflog", "show", "--format=%gs", "HEAD" })
    for i = #moves, 1, -1 do
        local from = moves[i]:match("^checkout: moving from (.+) to " .. vim.pesc(branch) .. "$")
        local base = origin_base_from(from, branch)
        if base then
            return base
        end
    end
    return nil
end

return {
    "https://github.com/sindrets/diffview.nvim",
    dependencies = {
        "nvim-lua/plenary.nvim",
    },
    keys = {
        {
            "<leader>gl",
            "<cmd>DiffviewOpen<CR>",
            desc = "List of all changed files",
        },
        {
            "<leader>gL",
            function()
                local base = origin_base()
                if not base then
                    vim.notify("Could not determine where this branch forked off", vim.log.levels.WARN)
                    return
                end
                vim.cmd("DiffviewOpen " .. base)
            end,
            desc = "List of changed files since origin branch",
        },
    },
    cmd = { "DiffviewOpen" },
    opts = function()
        local actions = require("diffview.actions")
        local file_nav = {
            { "n", "<C-/>", actions.select_prev_entry, { desc = "Open the diff for the previous file" } },
            { "n", "<C-'>", actions.select_next_entry, { desc = "Open the diff for the next file" } },
        }
        return {
            keymaps = {
                view = file_nav,
                file_panel = file_nav,
                file_history_panel = file_nav,
            },
        }
    end,
}
