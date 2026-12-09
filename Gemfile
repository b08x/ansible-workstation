# frozen_string_literal: true

source "https://rubygems.org"

gem "ansible_module"
gem "ansible-vault"
gem "ansible-wrapper"
gem "bake"
gem "bcrypt_pbkdf"
gem "decode"
gem "dotenv"
gem "journald-logger"
gem "rake"
gem "ratatui_ruby", "~> 1.4" # Enables TUI mode
gem "rubydex"
gem "ruby_tree_sitter"
gem "subspace"
gem "thor-interactive"
gem "tree_sitter_language_pack"
gem "yajl-ruby", require: "yajl"

# =============================================================================
# DEVELOPMENT & TEST DEPENDENCIES
# =============================================================================

group :development, :test do
  # Debugging
  gem "pry"
  gem "pry-byebug"

  # Testing
  gem "rack-test"
  gem "rspec"

  # Gherkin acceptance runner for features/*.feature (29 scenarios): the
  # implementer/verifier gates run `bundle exec cucumber`; before this pin the
  # gem was only installed globally, so the gates reported "not run: not in
  # the Gemfile bundle".
  gem "cucumber", "~> 12.0"

  # Code quality
  gem "rubocop"
  gem "rubocop-performance"
  gem "rubocop-rake"
  gem "rubocop-rspec"
  gem "rubocop-sequel"
  gem "rubocop-shopify"
  gem "rubocop-thread_safety"

  # Developer tools
  gem "solargraph"
end

gem "pycall", "~> 1.5"

gem "fpm", "~> 1.18"

gem "ruby-lsp", "~> 0.11.2"

gem "tty-command", "~> 0.10.1"

gem "tty-which", "~> 0.5.0"
