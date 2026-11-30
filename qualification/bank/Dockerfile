FROM revision-g0:0.25.0
WORKDIR /revision
ENV PYTHONPATH=/revision/src
COPY src/revision ./src/revision
COPY private/bank ./private/bank
COPY qualification/g1/e2e.config.ts qualification/g1/package.json ./
COPY qualification/bank/workflow.e2e.ts qualification/bank/challenges.e2e.ts ./
RUN ln -s /qualification/node_modules node_modules && python -c "from revision.authority import POLICY_VERSION; assert POLICY_VERSION == 'g2-v3'; print('ENGINE_POLICY_VERSION=' + POLICY_VERSION)" && ./node_modules/.bin/e2e list
CMD ["./node_modules/.bin/e2e","run"]
