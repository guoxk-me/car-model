import { readFile, stat } from 'node:fs/promises'
import assert from 'node:assert/strict'
import { NodeIO } from '@gltf-transform/core'
import { ALL_EXTENSIONS } from '@gltf-transform/extensions'
import { dedup, meshopt, prune } from '@gltf-transform/functions'
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer'
import validator from 'gltf-validator'

const input = 'assets/yu7-raw.glb'
const output = 'assets/yu7.glb'
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready])
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'meshopt.encoder': MeshoptEncoder,
  'meshopt.decoder': MeshoptDecoder
})
const car = await io.read(input)
const root = car.getRoot()
const materialNames = root.listMaterials().map((m) => m.getName())
const bakedPath = process.argv[2]

// AI modified: vertex shading keeps cavities dark as users change finishes.
if (bakedPath) {
  const shading = JSON.parse(await readFile(bakedPath, 'utf8'))
  for (const [index, mesh] of root.listMeshes().entries()) {
    if (!shading[index]) continue
    const [part] = mesh.listPrimitives()
    const gray = Buffer.from(shading[index], 'base64')
    assert.equal(gray.length, part.getAttribute('POSITION').getCount(), mesh.getName())
    if (gray.every((shade) => shade === 255)) continue
    const rgb = new Uint8Array(3 * gray.length)
    for (let v = 0; v < gray.length; v++) rgb.fill(gray[v], v * 3, v * 3 + 3)
    const colors = car
      .createAccessor()
      .setBuffer(root.listBuffers()[0])
      .setType('VEC3')
      .setArray(rgb)
      .setNormalized(true)
    part.setAttribute('COLOR_0', colors)
  }
}

// Preserve the precision of the fender reflections and the thin display lettering.
await car.transform(
  prune({ keepExtras: true }),
  dedup({ keepUniqueNames: true }),
  meshopt({ encoder: MeshoptEncoder, level: 'medium', quantizePosition: 16, quantizeNormal: 14 })
)
await io.write(output, car)
const decoded = await io.read(output)
const decodedRoot = decoded.getRoot()
const masks = decodedRoot
  .listNodes()
  .filter((n) => n.getMesh())
  .map((n) => n.getExtras().sceneMask)
assert(masks.length && masks.every((mask) => Number.isInteger(mask) && mask > 0 && mask < 32))
assert.equal(
  masks.reduce((used, mask) => used | mask, 0),
  31
)
assert.deepEqual(
  decodedRoot
    .listMaterials()
    .map((m) => m.getName())
    .sort(),
  materialNames.sort()
)

// The validator doesn't decode EXT_meshopt_compression, so validate its round trip.
for (const extension of decodedRoot.listExtensionsUsed()) {
  if (extension.extensionName === 'EXT_meshopt_compression') extension.dispose()
}
const report = await validator.validateBytes(await io.writeBinary(decoded), { maxIssues: 30 })
if (report.issues.numErrors) console.error(report.issues.messages.slice(0, 4))
assert.equal(report.issues.numErrors, 0)
console.log(
  'Validated',
  masks.length,
  'mesh nodes,',
  materialNames.length,
  'materials,',
  report.issues.numWarnings,
  'warnings.',
  (await stat(input)).size,
  '→',
  (await stat(output)).size,
  'bytes'
)
