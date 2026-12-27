// Copy only original raster product photos. Never modify the old project.
import {mkdir, readdir, copyFile, writeFile, stat} from 'node:fs/promises';
import {resolve,join,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
const source=process.argv[2];
if(!source){console.error('Usage: npm run import:media -- "C:\\path\\to\\original\\project"');process.exit(1)}
const root=resolve(source,'assets','images','products');
const dest=resolve(dirname(fileURLToPath(import.meta.url)),'public','media');
await mkdir(dest,{recursive:true});
const manifest={};
const supported=/\.(jpe?g|png|webp)$/i;
const explicit={100:'logitech-g502.png',64:'kingston-nvme-ssd.jpg',81:'tp-wa855re.jpg',80:'tp-c1200.jpg',53:'samsung-buds.png',60:'samsung-t7.jpg'};
async function copy(id,path){
  try{const info=await stat(path);if(!info.isFile()||info.size===0||info.size>20*1024*1024||!supported.test(path))return;const fn='product-'+id+path.match(supported)[0].toLowerCase();await copyFile(path,join(dest,fn));manifest[id]='/media/'+fn;}catch(e){if(e.code!=='ENOENT')throw e}
}
try{for(const filename of await readdir(join(root,'catalog'))){const match=filename.match(/^(\d+)\.(?:jpg|jpeg|png|webp)$/i);if(match)await copy(Number(match[1]),join(root,'catalog',filename));}}catch(e){if(e.code!=='ENOENT')throw e;}
for(const [id,name] of Object.entries(explicit)){await copy(id,join(root,name))}
const productCount=Object.keys(manifest).length;
const categories={"Audio":"headphones.svg","Cables & Chargers":"cables.svg","Gaming":"gaming.svg","Laptop Accessories":"laptop.svg","Mice & Keyboards":"mice-keyboard.svg","Monitors & Displays":"monitor.svg","Networking":"networking.svg","Smart Home":"smart-home.svg","Storage":"storage.svg","Wearables & Mobile":"wearable.svg"};
for(const [category,name] of Object.entries(categories)){
  const path=resolve(source,'assets','images','categories',name);
  try{const info=await stat(path);if(info.isFile()&&info.size>0&&info.size<2*1024*1024){const fn='category-'+name;await copyFile(path,join(dest,fn));manifest['category:'+category]='/media/'+fn;}}catch(e){if(e.code!=='ENOENT')throw e;}
}
await writeFile(join(dest,'manifest.json'),JSON.stringify(manifest,null,2)+'\n',{encoding:'utf8'});
console.log('Imported '+productCount+' product photos and '+(Object.keys(manifest).length-productCount)+' category images from the original project; originals were not changed.');
if(!productCount)console.log('No original raster product photos found. Missing photos will be labelled in the storefront.');
