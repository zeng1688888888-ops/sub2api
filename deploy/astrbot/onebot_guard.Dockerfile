# Build with this file on stdin, without a project or account build context.
# apt authenticates Debian's package indexes. Pin the resulting local image ID.
FROM node@sha256:1e2a191da7ef812346099744c3eabe9206ad21fdde53e9c2f5d2eaa76aeb60e0
RUN apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=15 -o APT::Update::Error-Mode=any update && apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=15 install --no-install-recommends -y iptables nftables
