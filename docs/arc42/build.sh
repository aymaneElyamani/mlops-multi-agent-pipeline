#!/usr/bin/env bash
# Build script to compile docs/arc42/index.adoc into standalone HTML and PDF.
# Engine priority:
#   1. System asciidoctor / asciidoctor-pdf in PATH
#   2. Project-local Ruby gems in docs/arc42/.gems (auto-installed via Homebrew Ruby if available)
#   3. Official Docker image (asciidoctor/docker-asciidoctor)

set -euo pipefail

# Resolve the directory containing this script so it works from any working directory.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INPUT_FILE="index.adoc"
HTML_OUTPUT="index.html"
PDF_OUTPUT="index.pdf"
LOCAL_GEM_HOME="${SCRIPT_DIR}/.gems"
DOCKER_IMAGE="${ASCIIDOCTOR_IMAGE:-asciidoctor/docker-asciidoctor:latest}"

# Find a modern Ruby >= 3.0 gem executable (prefers Homebrew Ruby over macOS system Ruby 2.6).
find_modern_ruby_bin() {
  local candidates=(
    "/opt/homebrew/opt/ruby/bin"
    /opt/homebrew/Cellar/ruby/3.*/bin
    /opt/homebrew/Cellar/ruby/4.*/bin
    "/usr/local/opt/ruby/bin"
  )
  for dir in "${candidates[@]}"; do
    if [ -x "${dir}/ruby" ] && [ -x "${dir}/gem" ]; then
      echo "${dir}"
      return 0
    fi
  done
  return 1
}

# Expose local gems while keeping Ruby's default stdlib gem directory intact.
configure_gem_env() {
  local ruby_bin="${1:-}"
  if [ -n "${ruby_bin}" ]; then
    export PATH="${ruby_bin}:${LOCAL_GEM_HOME}/bin:${PATH}"
  else
    export PATH="${LOCAL_GEM_HOME}/bin:${PATH}"
  fi
  export GEM_HOME="${LOCAL_GEM_HOME}"
  local default_gem_dir=""
  if command -v ruby >/dev/null 2>&1; then
    default_gem_dir="$(ruby -e 'print Gem.default_dir' 2>/dev/null || true)"
  fi
  export GEM_PATH="${LOCAL_GEM_HOME}${default_gem_dir:+:${default_gem_dir}}"
}

# Auto-bootstrap local asciidoctor + asciidoctor-pdf + rouge gems when modern Ruby is present.
ensure_local_gems() {
  local ruby_bin=""
  if ruby_bin="$(find_modern_ruby_bin)"; then
    configure_gem_env "${ruby_bin}"
    if ! command -v asciidoctor >/dev/null 2>&1 || ! command -v asciidoctor-pdf >/dev/null 2>&1 || ! "${ruby_bin}/ruby" -rlogger -e '' >/dev/null 2>&1; then
      echo "-> Installing asciidoctor, asciidoctor-pdf, rouge, and logger into ${LOCAL_GEM_HOME}..."
      mkdir -p "${LOCAL_GEM_HOME}"
      "${ruby_bin}/gem" install --no-document --install-dir "${LOCAL_GEM_HOME}" \
        asciidoctor asciidoctor-pdf rouge logger base64
    fi
    return 0
  fi

  if [ -d "${LOCAL_GEM_HOME}/bin" ]; then
    configure_gem_env ""
  fi
  command -v asciidoctor >/dev/null 2>&1 && command -v asciidoctor-pdf >/dev/null 2>&1
}

# Compile standalone HTML with embedded images (data-uri).
build_html() {
  if command -v asciidoctor >/dev/null 2>&1; then
    echo "-> Building ${HTML_OUTPUT} with asciidoctor..."
    (cd "${SCRIPT_DIR}" && asciidoctor \
      -a data-uri \
      -a allow-uri-read \
      -o "${HTML_OUTPUT}" \
      "${INPUT_FILE}")
  else
    echo "-> Building ${HTML_OUTPUT} with Docker (${DOCKER_IMAGE})..."
    docker run --rm \
      -v "${SCRIPT_DIR}:/documents" \
      -w /documents \
      "${DOCKER_IMAGE}" \
      asciidoctor \
        -a data-uri \
        -a allow-uri-read \
        -o "${HTML_OUTPUT}" \
        "${INPUT_FILE}"
  fi
}

# Compile A4 PDF with Rouge syntax highlighting.
build_pdf() {
  if command -v asciidoctor-pdf >/dev/null 2>&1; then
    echo "-> Building ${PDF_OUTPUT} with asciidoctor-pdf..."
    (cd "${SCRIPT_DIR}" && asciidoctor-pdf \
      -a source-highlighter=rouge \
      -a pdf-page-size=A4 \
      -o "${PDF_OUTPUT}" \
      "${INPUT_FILE}")
  else
    echo "-> Building ${PDF_OUTPUT} with Docker (${DOCKER_IMAGE})..."
    docker run --rm \
      -v "${SCRIPT_DIR}:/documents" \
      -w /documents \
      "${DOCKER_IMAGE}" \
      asciidoctor-pdf \
        -a source-highlighter=rouge \
        -a pdf-page-size=A4 \
        -o "${PDF_OUTPUT}" \
        "${INPUT_FILE}"
  fi
}

# Ensure we have either local asciidoctor tools (or Ruby 3+ to install them) or Docker.
if ! ensure_local_gems && ! command -v docker >/dev/null 2>&1; then
  echo "Error: Install asciidoctor + asciidoctor-pdf (or Ruby 3+ / Docker) first." >&2
  exit 1
fi

build_html
build_pdf

echo "Build complete:"
ls -lh "${SCRIPT_DIR}/${HTML_OUTPUT}" "${SCRIPT_DIR}/${PDF_OUTPUT}"
