import { visit } from 'unist-util-visit'
import type { Root, Text, Parent } from 'mdast'

const CITATION_PATTERN = /\[(\d+)\]/g

/**
 * A remark plugin: finds "[1]", "[2]" style markers the LLM was instructed
 * to emit (see assistant/instructions.md rule #5) inside plain text nodes,
 * and replaces them with a custom "citationRef" node. That node is mapped
 * to a real HTML element (via hName/hProperties) so react-markdown can
 * render it as a clickable badge — see MessageContent.tsx's `components`
 * override for the "citation-ref" tag.
 *
 * If the LLM doesn't emit any markers (imperfect compliance is possible —
 * this is a prompted behavior, not a hard guarantee), this plugin simply
 * finds no matches and leaves the text untouched.
 */
export function remarkCitationRefs() {
  return (tree: Root) => {
    visit(tree, 'text', (node: Text, index, parent: Parent | undefined) => {
      if (!parent || typeof index !== 'number') return
      if (!CITATION_PATTERN.test(node.value)) return
      CITATION_PATTERN.lastIndex = 0

      const newNodes: Array<Text | Record<string, unknown>> = []
      let lastIndex = 0
      let match: RegExpExecArray | null

      while ((match = CITATION_PATTERN.exec(node.value)) !== null) {
        if (match.index > lastIndex) {
          newNodes.push({ type: 'text', value: node.value.slice(lastIndex, match.index) })
        }
        newNodes.push({
          type: 'citationRef',
          data: {
            hName: 'citation-ref',
            hProperties: { 'data-citation-number': match[1] },
          },
          children: [{ type: 'text', value: match[1] }],
        })
        lastIndex = match.index + match[0].length
      }
      if (lastIndex < node.value.length) {
        newNodes.push({ type: 'text', value: node.value.slice(lastIndex) })
      }

      parent.children.splice(index, 1, ...(newNodes as never[]))
    })
  }
}