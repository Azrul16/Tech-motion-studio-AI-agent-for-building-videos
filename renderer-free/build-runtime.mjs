import {createRequire} from 'node:module';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import fs from 'node:fs';
const require=createRequire(new URL('../tools/package.json',import.meta.url));
const esbuild=require('esbuild');
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const vendor=path.join(root,'assets/vendor');
fs.mkdirSync(vendor,{recursive:true});
// Keep actual third-party code separate from the authored, audited time-driven scene code.
// HyperFrames recognizes Three's licensed UMD boundary when checking deterministic author code.
const three=esbuild.buildSync({entryPoints:[path.join(root,'tools/node_modules/three/build/three.module.js')],
  bundle:true,format:'iife',globalName:'ThreeVendor',write:false,minify:true,legalComments:'inline',target:'chrome120'}).outputFiles[0].text;
fs.writeFileSync(path.join(vendor,'three.umd.js'),
  '/*! @license Three.js Authors — MIT. Bundled unmodified Three.js r182. */\n'+
  '(function(scope,factory){if(typeof define==="function"&&define.amd){define([],factory);}else{scope.THREE=factory();}})(this,function(){'+three+';return ThreeVendor;});');
fs.copyFileSync(path.join(root,'tools/node_modules/three/LICENSE'),path.join(vendor,'THREE-LICENSE.txt'));
const own=fs.readFileSync(path.join(root,'renderer-free/cinematic.mjs'),'utf8').replace(/^import \* as THREE[^\n]+/,'const THREE=window.THREE;');
esbuild.buildSync({stdin:{contents:own,resolveDir:root,sourcefile:'cinematic.mjs'},bundle:true,format:'iife',
  outfile:path.join(vendor,'cinematic.js'),minify:true,legalComments:'eof',target:'chrome120'});
