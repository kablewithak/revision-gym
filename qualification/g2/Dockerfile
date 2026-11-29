FROM revision-g1:0.25.0
WORKDIR /revision/g2
ENV REVISION_SUITE=engine
COPY qualification/g2/invariants.e2e.ts qualification/g2/inspect_invariants.py qualification/g2/test_authority.py ./
RUN cp /revision/e2e.config.ts /revision/package.json . && ln -s /qualification/node_modules node_modules && ln -s /revision/private private
CMD ["node", "/revision/runner.mjs"]
