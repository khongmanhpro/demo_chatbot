
export const getKbTypeLabel = (type) => {
  const labels = {
    lightrag: 'LightRAG',
    chroma: 'Chroma',
    milvus: 'Milvus',
    llamaindex: 'LlamaIndex'
  };
  return labels[type] || type;
};

export const getKbTypeColor = (type) => {
  const colors = {
    lightrag: 'purple',
    chroma: 'orange',
    milvus: 'red',
    llamaindex: 'green'
  };
  return colors[type] || 'blue';
};
