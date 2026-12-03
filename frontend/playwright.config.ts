import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:'./tests',workers:1,retries:0,timeout:180000,reporter:'line',outputDir:'../outputs/ui-verification/test-results',use:{baseURL:'http://127.0.0.1:5173',headless:true,launchOptions:process.platform==='win32'?{channel:'chrome'}:{},trace:'off',screenshot:'off',video:'off'}});
