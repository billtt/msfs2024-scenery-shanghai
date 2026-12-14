// Run after npm install --prefix cache --ignore-scripts gltf-validator@2.0.0-dev.3.10
const fs = require("node:fs")
const path = require("node:path")
const validator = require("../cache/node_modules/gltf-validator")
const lib = path.resolve(process.argv[2] || "build/full", "PackageSources/sh24_s20_models")
const images = new Map()
const stats = {files:0, errors:0, warnings:0, info:{}}
async function verify() {
  for(const name of fs.readdirSync(lib)){
    if (name === "texture" || name.startsWith(".")) continue
    const folder=path.join(lib,name)
    for(const file of fs.readdirSync(folder).filter(f=>f.endsWith(".gltf"))){
      const result=await validator.validateBytes(Uint8Array.from(fs.readFileSync(path.join(folder,file))),{
        uri:file,
        maxIssues:1000,
        externalResourceFunction: async (uri)=>{
          const resource = path.resolve(folder,uri)
          if(!resource.startsWith(lib+path.sep))throw new Error("URI escaped library")
          if(uri.endsWith(".png")){
            if(!images.has(uri))images.set(uri,fs.readFileSync(resource))
            return images.get(uri)
          }
          return Uint8Array.from(fs.readFileSync(resource))
        }
      })
      const {numErrors,numWarnings,messages}=result.issues
      stats.files++
      stats.errors+=numErrors
      stats.warnings+=numWarnings
      for (const m of messages){
        if(!stats.info[m.code])console.log(file,m)
        stats.info[m.code]=(stats.info[m.code]||0)+1
      }
    }
  }
  console.log(JSON.stringify(stats))
  if(stats.errors||stats.warnings||!stats.files)process.exitCode=1
}
verify().catch(e=>{console.error(e);process.exitCode=1})
