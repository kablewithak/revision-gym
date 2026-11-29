FROM revision-g0:0.25.0
WORKDIR /revision
ENV PYTHONPATH=/revision/src REVISION_SUITE=engine
COPY src/revision ./src/revision
COPY private/g1 ./private/g1
COPY qualification/g1/e2e.config.ts qualification/g1/package.json qualification/g1/runner.mjs ./
COPY qualification/g2/invariants.e2e.ts qualification/g2/inspect_invariants.py qualification/g2/test_authority.py ./
RUN ln -s /qualification/node_modules node_modules && python -c "from revision.authority import POLICY_VERSION; assert POLICY_VERSION == 'g2-v2', POLICY_VERSION; print('ENGINE_POLICY_VERSION=' + POLICY_VERSION)" && node --version && ./node_modules/.bin/e2e list
CMD ["node", "runner.mjs"]
