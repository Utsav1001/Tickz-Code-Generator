FROM texlive/texlive:latest-small

# Install latexmk, dvisvgm, and essential TikZ/standalone packages
RUN tlmgr update --self && \
    tlmgr install \
    latexmk \
    dvisvgm \
    standalone \
    pgf \
    xkeyval \
    currfile \
    amsmath

WORKDIR /workspace

ENTRYPOINT ["latexmk"]
CMD ["-pdf", "-interaction=nonstopmode", "generated.tex"]
