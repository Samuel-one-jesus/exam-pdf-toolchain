FROM debian:bookworm-slim
WORKDIR /toolchain
COPY install-deps.sh /toolchain/
RUN chmod +x install-deps.sh && ./install-deps.sh && rm -rf /var/lib/apt/lists/*
COPY . /toolchain/
RUN chmod +x build.sh test.sh install-deps.sh
CMD ["./test.sh"]
