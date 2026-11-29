FROM revision-g0:0.25.0
WORKDIR /revision
ENV PYTHONPATH=/revision/src REVISION_SUITE=dependencies
COPY src/revision ./src/revision
COPY private/g2 ./private/g2
COPY qualification/g1/e2e.config.ts qualification/g1/package.json qualification/g1/runner.mjs ./
COPY qualification/g2-dependencies/workflow.e2e.ts ./
RUN ln -s /qualification/node_modules node_modules && python -c "from revision.authority import POLICY_VERSION; assert POLICY_VERSION == 'g2-v2', POLICY_VERSION; print('ENGINE_POLICY_VERSION=' + POLICY_VERSION)" && ./node_modules/.bin/e2e list
CMD ["node", "runner.mjs"]
