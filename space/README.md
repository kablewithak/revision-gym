# REVISION public research experience

D1 visual prototype. Plain static HTML, CSS and JS: no dependencies or credentials. This slice qualifies editorial layout and the three-plane interaction before selecting a full rendering stack. The scene is illustrative, not a source-level replay. The frozen research engine and evaluator are out of scope.

From repository root: python -m http.server 8000 --directory space
Open http://localhost:8000. Test at desktop and mobile widths; use timeline keyboard arrows and both layer states. Reduced motion should disable transitions.

Next: actual trace export with allowlisted fields and source hashes; cinematic timeline and visual refinements; automated browser qualification; gated GitHub Actions deployment to a dedicated HF Space. Publish only reviewed static output, never private fixtures or raw journals. No token needed until deployment.

## D2 rendering laboratory (separate from the existing page)

Use Node.js 22 and Python 3.12 or compatible. From the repository root:

```powershell
npm --prefix space install --no-audit --no-fund
npm --prefix space run test:geometry
python -m http.server 8000 --directory space
```

Visit http://localhost:8000/lab.html. Play, scrub, adjust separation and viewing angle. GitHub Actions runs the geometry and Chromium browser checks and captures 24 screenshots across three viewport sizes. Download the rendering-lab-qualification artifact from the run. The initial install generates a lockfile; commit the reviewed lockfile before the public build. Direct dependencies are pinned; transitive dependencies are not yet locked. Human visual review, real hardware performance, other browsers and research replay are not qualified. No HF deployment or secrets are involved. The old exhibit stays until the replacement is accepted.
