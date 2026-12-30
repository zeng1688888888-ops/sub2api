# Pass just this Dockerfile on stdin, never a project or QQ directory. No client code here.
FROM node@sha256:1e2a191da7ef812346099744c3eabe9206ad21fdde53e9c2f5d2eaa76aeb60e0
RUN apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=20 -o APT::Update::Error-Mode=any update && \
    apt-get -o Acquire::Retries=1 -o Acquire::http::Timeout=20 install --no-install-recommends -y \
    libx11-6 libx11-xcb1 libxext6 libglib2.0-0 libunwind8 libssh2-1 libgssapi-krb5-2 \
    libgtk-3-0 libnss3 libgbm1 libasound2 libcups2 libatk-bridge2.0-0 libxkbcommon0 libudev1
