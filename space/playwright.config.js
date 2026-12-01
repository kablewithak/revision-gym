import {defineConfig} from "@playwright/test";
export default defineConfig({
 testDir:"./tests",testMatch:"**/*.spec.js",timeout:60000,workers:1,reporter:[["list"],["html",{open:"never"}]],
 use:{baseURL:"http://127.0.0.1:8000",browserName:"chromium",launchOptions:{args:["--use-angle=swiftshader","--enable-unsafe-swiftshader"]},trace:"retain-on-failure"},
 webServer:{command:"python -m http.server 8000 --bind 127.0.0.1",url:"http://127.0.0.1:8000/lab.html",reuseExistingServer:!process.env.CI,timeout:20000}
});