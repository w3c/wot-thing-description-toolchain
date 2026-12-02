#!/usr/bin/env node
// Expand the valid instances and the validated snippets with the generated JSON-LD context, report the keys it misses,
// and check that compacting the expansion gives the document back.

import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import jsonld from "jsonld";
import { parse } from "yaml";

const REPO_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const INSTANCES = join(REPO_ROOT, "tests", "resources", "td");
const SNIPPETS = join(REPO_ROOT, "resources", "snippets");
const SNIPPET_METADATA = join(SNIPPETS, "_snippets.yaml");
const CONTEXT = join(REPO_ROOT, "resources", "gens", "jsonldcontext", "context.jsonld");
const CONTEXT_URL = "https://www.w3.org/ns/wot-next/td";
const KNOWN_ROUND_TRIP_DIFFERENCES = join(REPO_ROOT, "tests", "resources", "known_failures", "jsonld_roundtrip.yaml");

const KNOWN_LIST = relative(REPO_ROOT, KNOWN_ROUND_TRIP_DIFFERENCES);

const EXIT_FAILED_INSTANCES = 1;
const EXIT_UNUSABLE_INPUT = 2;

/** Return the paths of the instances below `directory` that the schema accepts. */
function validInstances(directory) {
  return readdirSync(directory, { recursive: true })
    .filter((path) => path.endsWith(".jsonld") && path.split(/[\\/]/).includes("valid"))
    .map((path) => join(directory, path))
    .sort();
}

/** Return the paths of the snippets that `_snippets.yaml` does not exclude from validation. */
function validatedSnippets() {
  const metadata = parse(readFileSync(SNIPPET_METADATA, "utf8"));
  return Object.entries(metadata.snippets)
    .filter(([, entry]) => entry?.validate !== false)
    .map(([name]) => join(SNIPPETS, `${name}.json`))
    .sort();
}

/** Return the term names and IRIs that the context defines in any scope, and the vocabularies that other keys fall into. */
function definedBy(context) {
  const names = new Set();
  const iris = new Set();
  const vocabularies = new Set();
  const visit = (scope, prefixes, vocabulary) => {
    vocabulary = scope["@vocab"] ?? vocabulary;
    vocabularies.add(vocabulary);
    prefixes = { ...prefixes };
    for (const [key, definition] of Object.entries(scope)) {
      if (!key.startsWith("@") && typeof definition === "string") prefixes[key] = definition;
    }
    const expand = (name) => {
      const [prefix, ...rest] = name.split(":");
      if (rest.length === 0) return vocabulary + name;
      return prefix in prefixes ? prefixes[prefix] + rest.join(":") : name;
    };
    for (const [key, definition] of Object.entries(scope)) {
      if (key.startsWith("@")) continue;
      names.add(key);
      if (typeof definition === "string") {
        iris.add(expand(definition));
      } else {
        iris.add(expand(definition["@id"] ?? key));
        if (definition["@context"]) visit(definition["@context"], prefixes, vocabulary);
      }
    }
  };
  visit(context, {}, "");
  return { names, iris, vocabularies };
}

/**
 * Return the IRIs in `expanded` that came from a key the context defines, but not where the instance uses it.
 * A key that the context defines nowhere is an extension of the instance; it falls into the vocabulary by design.
 */
function misplacedTerms(expanded, { names, iris, vocabularies }) {
  const found = new Set();
  const check = (iri) => {
    if (iris.has(iri)) return;
    const vocabulary = [...vocabularies].find((candidate) => iri.startsWith(candidate));
    if (vocabulary !== undefined && names.has(iri.slice(vocabulary.length))) found.add(iri);
  };
  const visit = (value) => {
    if (Array.isArray(value)) return value.forEach(visit);
    if (value === null || typeof value !== "object") return;
    for (const [key, held] of Object.entries(value)) {
      if (key === "@type") [held].flat().forEach(check);
      if (!key.startsWith("@")) check(key);
      visit(held);
    }
  };
  visit(expanded);
  return [...found].sort();
}

const isPlainObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
const isLanguageTag = (key) => /^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{1,8})*$/.test(key);

/**
 * Return `value` without the differences in form that compaction is free to make:
 * `@id` and its alias `id`, an array of one plain value and that value, the case of a language tag, the order of keys.
 */
function comparable(value) {
  if (Array.isArray(value)) {
    return value.length === 1 && !isPlainObject(value[0]) ? comparable(value[0]) : value.map(comparable);
  }
  if (!isPlainObject(value)) return value;
  const entries = Object.entries(value)
    .filter(([key]) => key !== "@context")
    .map(([key, held]) => [key === "@id" ? "id" : isLanguageTag(key) ? key.toLowerCase() : key, comparable(held)]);
  return Object.fromEntries(entries.sort(([left], [right]) => (left < right ? -1 : left > right ? 1 : 0)));
}

/** Return the JSON pointers at which `compacted` differs from `original`. */
function differingPaths(original, compacted, path = "") {
  if (JSON.stringify(original) === JSON.stringify(compacted)) return [];
  if (isPlainObject(original) && isPlainObject(compacted)) {
    const keys = [...new Set([...Object.keys(original), ...Object.keys(compacted)])].sort();
    return keys.flatMap((key) => differingPaths(original[key], compacted[key], `${path}/${key}`));
  }
  if (Array.isArray(original) && Array.isArray(compacted) && original.length === compacted.length) {
    return original.flatMap((held, index) => differingPaths(held, compacted[index], `${path}/${index}`));
  }
  return [path];
}

/** Return the documents that are known to differ after a round trip, each with its reason and its differing paths. */
function knownRoundTripDifferences() {
  const listed = parse(readFileSync(KNOWN_ROUND_TRIP_DIFFERENCES, "utf8")).documents ?? {};
  return new Map(
    Object.entries(listed).map(([name, { reason, differences }]) => {
      if (typeof reason !== "string" || !Array.isArray(differences) || differences.length === 0) {
        throw new Error(`${KNOWN_LIST}: ${name} needs a reason and at least one difference`);
      }
      return [name, { reason, differences: [...differences].sort() }];
    }),
  );
}

let context;
try {
  context = JSON.parse(readFileSync(CONTEXT, "utf8"));
} catch (error) {
  console.error(`ERROR: ${CONTEXT}: generated JSON-LD context could not be read: ${error.message}`);
  process.exit(EXIT_UNUSABLE_INPUT);
}
const defined = definedBy(context["@context"]);

/** Serve the generated context under the URL that instances name; nothing is fetched from the network. */
async function documentLoader(url) {
  if (url !== CONTEXT_URL) throw new Error(`context ${url} is not available offline`);
  return { contextUrl: null, documentUrl: url, document: context };
}

/** Return the contexts that `instance` names by URL and that this check cannot serve. */
function unavailableContexts(instance) {
  return [instance["@context"]].flat().filter((entry) => typeof entry === "string" && entry !== CONTEXT_URL);
}

const failures = [];
const skipped = [];
const toCheck = [];
let instances;
let knownDifferences;
try {
  instances = [...validInstances(INSTANCES), ...validatedSnippets()];
  knownDifferences = knownRoundTripDifferences();
} catch (error) {
  console.error(`ERROR: the documents to check could not be listed: ${error.message}`);
  process.exit(EXIT_UNUSABLE_INPUT);
}
for (const path of instances) {
  const name = relative(REPO_ROOT, path);
  try {
    const instance = JSON.parse(readFileSync(path, "utf8"));
    const unavailable = unavailableContexts(instance);
    if (unavailable.length > 0) {
      skipped.push(`${name}: names ${unavailable.join(", ")}, which is not available offline`);
      continue;
    }
    const expanded = await jsonld.expand(instance, { documentLoader, safe: true });
    const misplaced = misplacedTerms(expanded, defined);
    if (misplaced.length > 0) failures.push(`${name}: the context has no term here for ${misplaced.join(", ")}`);
    const compacted = await jsonld.compact(expanded, instance["@context"], { documentLoader });
    const differences = differingPaths(comparable(instance), comparable(compacted));
    const known = knownDifferences.get(name);
    knownDifferences.delete(name);
    if (differences.join("\n") !== (known?.differences ?? []).join("\n")) {
      const listed = known ? `; ${KNOWN_LIST} lists ${known.differences.join(", ")}` : "";
      failures.push(`${name}: compacting the expansion changes ${differences.join(", ") || "nothing"}${listed}`);
    } else if (known) {
      toCheck.push(`${name}: ${known.reason}`);
    }
  } catch (error) {
    failures.push(`${name}: expansion failed: ${error.message}`);
  }
}

if (instances.length === 0) {
  console.error(`ERROR: no valid instances found below ${INSTANCES} and no validated snippets below ${SNIPPETS}`);
  process.exit(EXIT_UNUSABLE_INPUT);
}
for (const name of knownDifferences.keys()) {
  failures.push(`${name}: listed in ${KNOWN_LIST}, but not checked`);
}
for (const skip of skipped) console.log(`SKIPPED: ${skip}`);
for (const entry of toCheck) console.log(`TO CHECK: ${entry}`);
if (failures.length > 0) {
  console.error(`ERROR: ${failures.length} of ${instances.length} document(s) fail:`);
  for (const failure of failures) console.error(`  ${failure}`);
  process.exit(EXIT_FAILED_INSTANCES);
}
const checked = instances.length - skipped.length;
console.log(`${checked} document(s) expand; the context has a term wherever they use one of its keys.`);
console.log(`${checked - toCheck.length} document(s) come back unchanged from compaction; ${toCheck.length} differ as listed in ${KNOWN_LIST}.`);
