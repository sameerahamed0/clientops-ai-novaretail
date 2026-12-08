import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, FileText, RefreshCw, Trash2, Upload } from "lucide-react";
import { apiRequest } from "@/api/client";
import { useToast } from "@/hooks/useToast";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Skeleton,
} from "@/components/ui/primitives";
import type { DocumentChunk, DocumentRecord } from "@/types";

export function KnowledgePage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [file, setFile] = useState<File | null>(null);
  const [category, setCategory] = useState("Policies");
  const [chunkSize, setChunkSize] = useState("800");
  const [chunkOverlap, setChunkOverlap] = useState("120");
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);

  const docsQ = useQuery({
    queryKey: ["documents"],
    queryFn: () => apiRequest<DocumentRecord[]>("/documents"),
  });

  const chunksQ = useQuery({
    queryKey: ["document-chunks", selectedDocId],
    enabled: Boolean(selectedDocId),
    queryFn: () => apiRequest<DocumentChunk[]>(`/documents/${selectedDocId}/chunks`),
  });

  const uploadMut = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("Please select a file");
      const fd = new FormData();
      fd.append("file", file);
      fd.append("category", category);
      fd.append("chunk_size", chunkSize);
      fd.append("chunk_overlap", chunkOverlap);
      fd.append("process_immediately", "true");
      return apiRequest<DocumentRecord>("/documents/upload", {
        method: "POST",
        body: fd,
      });
    },
    onSuccess: (doc) => {
      setFile(null);
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      toast({
        title: `Document '${doc.original_filename}' ingested`,
        description: `${doc.chunk_count} vector chunk(s) indexed.`,
        variant: "success",
      });
    },
    onError: (err) => {
      toast({
        title: "Upload failed",
        description: err instanceof Error ? err.message : undefined,
        variant: "error",
      });
    },
  });

  const reprocessMut = useMutation({
    mutationFn: (id: string) =>
      apiRequest<DocumentRecord>(`/documents/${id}/reprocess`, { method: "POST" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      if (selectedDocId) {
        queryClient.invalidateQueries({ queryKey: ["document-chunks", selectedDocId] });
      }
      toast({ title: "Document reprocessed", variant: "success" });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/documents/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      setSelectedDocId(null);
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      toast({ title: "Document deleted", variant: "success" });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Enterprise Knowledge Base</h1>
        <p className="text-sm text-muted-foreground">
          Upload PDF, DOCX, TXT, or Markdown files for chunking, embedding, and pgvector indexing.
        </p>
      </div>

      {/* Upload Form */}
      <Card className="p-5">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            uploadMut.mutate();
          }}
          className="grid gap-3 md:grid-cols-6 items-end"
        >
          <div className="md:col-span-2">
            <label className="text-xs font-medium">Document File</label>
            <Input
              type="file"
              accept=".pdf,.docx,.txt,.md"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
          </div>
          <div>
            <label className="text-xs font-medium">Category</label>
            <Input value={category} onChange={(e) => setCategory(e.target.value)} />
          </div>
          <div>
            <label className="text-xs font-medium">Chunk Size</label>
            <Input
              type="number"
              min={100}
              max={3000}
              value={chunkSize}
              onChange={(e) => setChunkSize(e.target.value)}
            />
          </div>
          <div>
            <label className="text-xs font-medium">Overlap</label>
            <Input
              type="number"
              min={0}
              max={600}
              value={chunkOverlap}
              onChange={(e) => setChunkOverlap(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={!file || uploadMut.isPending}>
            <Upload className="h-4 w-4" />
            {uploadMut.isPending ? "Ingesting..." : "Upload & Index"}
          </Button>
        </form>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7 p-5 space-y-3">
          <h2 className="text-sm font-semibold">Organization Documents</h2>
          {docsQ.isLoading ? (
            <Skeleton className="h-48" />
          ) : (docsQ.data || []).length === 0 ? (
            <EmptyState
              icon={<FileText className="h-5 w-5" />}
              title="No documents uploaded yet"
              description="Upload policies or support guides above to make them searchable by the RAG engine."
            />
          ) : (
            <div className="divide-y divide-border">
              {(docsQ.data || []).map((doc) => (
                <div key={doc.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium truncate">{doc.original_filename}</p>
                    <p className="text-xs text-muted-foreground">
                      {doc.category} • {(doc.file_size_bytes / 1024).toFixed(1)} KB •{" "}
                      {doc.chunk_count} chunks
                    </p>
                    {doc.error_message && (
                      <p className="text-xs text-red-600 mt-0.5">{doc.error_message}</p>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <Badge
                      variant={
                        doc.status === "completed"
                          ? "success"
                          : doc.status === "failed"
                          ? "danger"
                          : "warning"
                      }
                    >
                      {doc.status}
                    </Badge>
                    <Button
                      size="sm"
                      variant="outline"
                      title="Inspect chunks"
                      onClick={() => setSelectedDocId(doc.id)}
                    >
                      <Eye className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      title="Reprocess"
                      onClick={() => reprocessMut.mutate(doc.id)}
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      title="Delete"
                      onClick={() => deleteMut.mutate(doc.id)}
                    >
                      <Trash2 className="h-3.5 w-3.5 text-red-500" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="lg:col-span-5 p-5 space-y-3">
          <h2 className="text-sm font-semibold">Chunk Inspector</h2>
          {!selectedDocId ? (
            <p className="text-xs text-muted-foreground">
              Select the eye icon on any document to inspect its extracted chunks and source locations.
            </p>
          ) : chunksQ.isLoading ? (
            <Skeleton className="h-48" />
          ) : (
            <div className="max-h-[460px] overflow-y-auto space-y-2.5 pr-1">
              {(chunksQ.data || []).map((ch) => (
                <div key={ch.id} className="rounded border border-border p-3 text-xs space-y-1">
                  <div className="flex justify-between font-medium text-muted-foreground">
                    <span>{ch.source_location}</span>
                    <span>{ch.token_count} words</span>
                  </div>
                  <p className="whitespace-pre-wrap leading-relaxed">{ch.content}</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
