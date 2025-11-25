<template>
  <div class="database-empty" v-if="!state.showPage">
    <a-empty>
      <template #description>
        <span>
          Đi tới trang <router-link to="/setting" style="color: var(--main-color); font-weight: bold;">Cài đặt</router-link> để bật Sơ đồ tri thức.
        </span>
      </template>
    </a-empty>
  </div>
  <div class="graph-container layout-container" v-else>
    <HeaderComponent
      title="Cơ sở dữ liệu đồ thị"
    >
      <template #actions>
        <div class="status-wrapper">
          <div class="status-indicator" :class="graphStatusClass"></div>
          <span class="status-text">{{ graphStatusText }}</span>
        </div>
        <a-button type="default" @click="openLink('http://localhost:7474/')" :icon="h(GlobalOutlined)">
          Trình duyệt Neo4j
        </a-button>
        <a-button type="primary" @click="state.showModal = true" ><UploadOutlined/> Tải lên tập tin</a-button>
        <a-button v-if="unindexedCount > 0" type="primary" @click="indexNodes" :loading="state.indexing">
          <SyncOutlined v-if="!state.indexing"/> Thêm chỉ mục cho {{ unindexedCount }} nút
        </a-button>
      </template>
    </HeaderComponent>

    <div class="container-outter">
      <GraphCanvas
        ref="graphRef"
        :graph-data="graphData"
        :highlight-keywords="[state.searchInput]"
      >
        <template #top>
          <div class="actions">
            <div class="actions-left">
              <a-input
                v-model:value="state.searchInput"
                placeholder="Nhập thực thể cần truy vấn"
                style="width: 300px"
                @keydown.enter="onSearch"
                allow-clear
              >
                <template #suffix>
                  <component :is="state.searchLoading ? LoadingOutlined : SearchOutlined" @click="onSearch" />
                </template>
              </a-input>
            </div>
            <div class="actions-right">
              <a-button type="default" @click="state.showInfoModal = true" :icon="h(InfoCircleOutlined)">
                Hướng dẫn
              </a-button>
              <a-input
                v-model:value="sampleNodeCount"
                placeholder="Số lượng bộ ba truy vấn"
                style="width: 100px"
                @keydown.enter="loadSampleNodes"
                :loading="state.fetching"
              >
                <template #suffix>
                  <component :is="state.fetching ? LoadingOutlined : ReloadOutlined" @click="loadSampleNodes" />
                </template>
              </a-input>
            </div>
          </div>
        </template>
        <template #content>
          <a-empty v-show="graphData.nodes.length === 0" style="padding: 4rem 0;"/>
        </template>
        <template #bottom>
          <div class="footer">
            <GraphInfoPanel
              :graph-info="graphInfo"
              :graph-data="graphData"
              :unindexed-count="unindexedCount"
              :model-matched="modelMatched"
              @index-nodes="indexNodes"
              @export-data="exportGraphData"
            />
          </div>
        </template>
      </GraphCanvas>
    </div>

    <a-modal
      :open="state.showModal" title="Tải lên tập tin"
      @ok="addDocumentByFile"
      @cancel="() => state.showModal = false"
      ok-text="Thêm vào CSDL đồ thị" cancel-text="Hủy"
      :confirm-loading="state.processing">
      <div class="upload">
        <div class="note">
          <p>Nội dung tập tin tải lên tham khảo định dạng trong test/data/A_Dream_of_Red_Mansions_tiny.jsonl:</p>
        </div>
        <a-upload-dragger
          class="upload-dragger"
          v-model:fileList="fileList"
          name="file"
          :fileList="fileList"
          :max-count="1"
          accept=".jsonl"
          action="/api/knowledge/files/upload?allow_jsonl=true"
          :headers="getAuthHeaders()"
          @change="handleFileUpload"
          @drop="handleDrop"
        >
          <p class="ant-upload-text">Nhấp hoặc kéo thả tập tin vào đây để tải lên</p>
          <p class="ant-upload-hint">
            Hiện tại chỉ hỗ trợ tải lên tập tin jsonl.
          </p>
        </a-upload-dragger>
      </div>
    </a-modal>

    <!-- Popup hướng dẫn -->
    <a-modal
      :open="state.showInfoModal"
      title="Hướng dẫn CSDL đồ thị"
      @cancel="() => state.showInfoModal = false"
      :footer="null"
      width="600px"
    >
      <div class="info-content">
        <p>Trang này hiển thị thông tin sơ đồ tri thức trong cơ sở dữ liệu đồ thị Neo4j.</p>
        <p>Nội dung hiển thị cụ thể bao gồm:</p>
        <ul>
          <li>Các nút có nhãn <code>Entity</code></li>
          <li>Các cạnh quan hệ có loại <code>RELATION</code></li>
        </ul>
        <p>Lưu ý:</p>
        <ul>
          <li>Ở đây chỉ hiển thị các thực thể và quan hệ do người dùng tải lên, không bao gồm sơ đồ được tạo tự động trong kho kiến thức.</li>
          <li>Logic truy vấn dựa trên phương thức <code>get_sample_nodes</code> trong <code>graphbase.py</code>:</li>
        </ul>
        <pre><code>MATCH (n:Entity)-[r]-&gt;(m:Entity)
RETURN
    {id: elementId(n), name: n.name} AS h,
    {type: r.type, source_id: elementId(n), target_id: elementId(m)} AS r,
    {id: elementId(m), name: m.name} AS t
LIMIT $num</code></pre>
        <p>Để xem toàn bộ nội dung cơ sở dữ liệu Neo4j, vui lòng sử dụng nút "Trình duyệt Neo4j" để truy cập giao diện gốc.</p>
      </div>
    </a-modal>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, h } from 'vue';
import { message } from 'ant-design-vue';
import { useConfigStore } from '@/stores/config';
import { UploadOutlined, SyncOutlined, GlobalOutlined, InfoCircleOutlined, SearchOutlined, ReloadOutlined, LoadingOutlined, HighlightOutlined } from '@ant-design/icons-vue';
import HeaderComponent from '@/components/HeaderComponent.vue';
import { neo4jApi } from '@/apis/graph_api';
import { useUserStore } from '@/stores/user';
import GraphCanvas from '@/components/GraphCanvas.vue';
import GraphInfoPanel from '@/components/GraphInfoPanel.vue';

const configStore = useConfigStore();
const cur_embed_model = computed(() => configStore.config?.embed_model);
const modelMatched = computed(() => !graphInfo?.value?.embed_model_name || graphInfo.value.embed_model_name === cur_embed_model.value)

const graphRef = ref(null)
const graphInfo = ref(null)
const fileList = ref([]);
const sampleNodeCount = ref(100);
const graphData = reactive({
  nodes: [],
  edges: [],
});

const state = reactive({
  fetching: false,
  loadingGraphInfo: false,
  searchInput: '',
  searchLoading: false,
  showModal: false,
  showInfoModal: false,
  processing: false,
  indexing: false,
  showPage: true,
})

// Tính số lượng nút chưa được lập chỉ mục
const unindexedCount = computed(() => {
  return graphInfo.value?.unindexed_node_count || 0;
});

const loadGraphInfo = () => {
  state.loadingGraphInfo = true
  neo4jApi.getInfo()
    .then(data => {
      console.log(data)
      graphInfo.value = data.data
      state.loadingGraphInfo = false
    })
    .catch(error => {
      console.error(error)
      message.error(error.message || 'Tải thông tin CSDL đồ thị thất bại')
      state.loadingGraphInfo = false
    })
}

const addDocumentByFile = () => {
  state.processing = true
  const files = fileList.value.filter(file => file.status === 'done').map(file => file.response.file_path)
  neo4jApi.addEntities(files[0])
    .then((data) => {
      if (data.status === 'success') {
        message.success(data.message);
        state.showModal = false;
      } else {
        throw new Error(data.message);
      }
    })
    .catch((error) => {
      console.error(error)
      message.error(error.message || 'Thêm tập tin thất bại');
    })
    .finally(() => state.processing = false)
};

const loadSampleNodes = () => {
  state.fetching = true
  neo4jApi.getSampleNodes('neo4j', sampleNodeCount.value)
    .then((data) => {
      graphData.nodes = data.result.nodes
      graphData.edges = data.result.edges
      console.log(graphData)
      // Làm mới một lần sau khi tải lần đầu để tránh kích thước container chưa ổn định
      setTimeout(() => graphRef.value?.refreshGraph?.(), 500)
    })
    .catch((error) => {
      console.error(error)
      message.error(error.message || 'Tải nút thất bại');
    })
    .finally(() => state.fetching = false)
}

const onSearch = () => {
  if (state.searchLoading) {
    message.error('Vui lòng thử lại sau')
    return
  }

  if (graphInfo?.value?.embed_model_name !== cur_embed_model.value) {
    // Tùy chọn: Nhắc nhở mô hình không nhất quán
  }

  if (!state.searchInput) {
    message.error('Vui lòng nhập thực thể cần truy vấn')
    return
  }

  state.searchLoading = true
  neo4jApi.queryNode(state.searchInput)
    .then((data) => {
      if (!data.result || !data.result.nodes || !data.result.edges) {
        throw new Error('Định dạng dữ liệu trả về không chính xác');
      }
      graphData.nodes = data.result.nodes
      graphData.edges = data.result.edges
      if (graphData.nodes.length === 0) {
        message.info('Không tìm thấy thực thể liên quan')
      }
      console.log(data)
      console.log(graphData)
      graphRef.value?.refreshGraph?.()
    })
    .catch((error) => {
      console.error('Lỗi truy vấn:', error);
      message.error(`Lỗi truy vấn: ${error.message || 'Lỗi không xác định'}`);
    })
    .finally(() => state.searchLoading = false)
};

onMounted(() => {
  loadGraphInfo();
  loadSampleNodes();
});

const handleFileUpload = (event) => {
  console.log(event)
  console.log(fileList.value)
}

const handleDrop = (event) => {
  console.log(event)
  console.log(fileList.value)
}

const graphStatusClass = computed(() => {
  if (state.loadingGraphInfo) return 'loading';
  return graphInfo.value?.status === 'open' ? 'open' : 'closed';
});

const graphStatusText = computed(() => {
  if (state.loadingGraphInfo) return 'Đang tải';
  return graphInfo.value?.status === 'open' ? 'Đã kết nối' : 'Đã đóng';
});


// Thêm chỉ mục cho các nút chưa được lập chỉ mục
const indexNodes = () => {
  // Kiểm tra xem embed_model_name có giống nhau không
  if (!modelMatched.value) {
    message.error(`Mô hình vector không khớp, không thể thêm chỉ mục. Mô hình hiện tại là ${cur_embed_model.value}, mô hình CSDL đồ thị là ${graphInfo.value?.embed_model_name}`)
    return
  }

  if (state.processing) {
    message.error('Hệ thống đang xử lý, vui lòng thử lại sau')
    return
  }

  state.indexing = true;
  neo4jApi.indexEntities('neo4j')
    .then(data => {
      message.success(data.message || 'Thêm chỉ mục thành công');
      // Làm mới thông tin sơ đồ
      loadGraphInfo();
    })
    .catch(error => {
      console.error(error);
      message.error(error.message || 'Thêm chỉ mục thất bại');
    })
    .finally(() => {
      state.indexing = false;
    });
};

const getAuthHeaders = () => {
  const userStore = useUserStore();
  return userStore.getAuthHeaders();
};

const exportGraphData = () => {
  const dataStr = JSON.stringify({
    nodes: graphData.nodes,
    edges: graphData.edges,
    graphInfo: graphInfo.value,
    exportTime: new Date().toISOString()
  }, null, 2);

  const dataBlob = new Blob([dataStr], { type: 'application/json' });
  const url = URL.createObjectURL(dataBlob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `graph-data-${new Date().toISOString().slice(0, 10)}.json`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);

  message.success('Dữ liệu sơ đồ đã được xuất');
};

const showQueryHistory = () => {
  // Có thể triển khai chức năng lịch sử truy vấn tại đây
  message.info('Chức năng lịch sử truy vấn đang phát triển...');
};

const openLink = (url) => {
  window.open(url, '_blank')
}

</script>

<style lang="less" scoped>
@graph-header-height: 55px;

.graph-container {
  padding: 0;

  .header-container {
    height: @graph-header-height;
  }
}

.status-wrapper {
  display: flex;
  align-items: center;
  margin-right: 16px;
  font-size: 14px;
  color: rgba(0, 0, 0, 0.65);
}

.status-text {
  margin-left: 8px;
}

.status-indicator {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  display: inline-block;

  &.loading {
    background-color: #faad14;
    animation: pulse 1.5s infinite ease-in-out;
  }

  &.open {
    background-color: #52c41a;
  }

  &.closed {
    background-color: #f5222d;
  }
}

@keyframes pulse {
  0% {
    transform: scale(0.8);
    opacity: 0.5;
  }
  50% {
    transform: scale(1.2);
    opacity: 1;
  }
  100% {
    transform: scale(0.8);
    opacity: 0.5;
  }
}


.upload {
  margin-bottom: 20px;

  .upload-dragger {
    margin: 0px;
  }
}

.container-outter {
  width: 100%;
  height: calc(100vh - @graph-header-height);
  overflow: hidden;
  background: var(--gray-10);

  .actions,
  .footer {
    display: flex;
    justify-content: space-between;
    margin: 20px 0;
    padding: 0 24px;
    width: 100%;
  }
}

.actions {
  top: 0;

  .actions-left, .actions-right {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  :deep(.ant-input) {
    padding: 2px 10px;
  }

  button {
    height: 37px;
    box-shadow: none;
  }
}
</style>
