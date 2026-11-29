FROM revision-g0:0.25.0
WORKDIR /revision
ENV PYTHONPATH=/revision/src
COPY src/revision ./src/revision
COPY private/g1 ./private/g1
COPY qualification/g1/e2e.config.ts qualification/g1/package.json qualification/g1/workflow.e2e.ts qualification/g1/runner.mjs ./
RUN ln -s /qualification/node_modules /revision/node_modules
CMD ["node", "runner.mjs"]
