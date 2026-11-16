import React, { Suspense, lazy } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import "@/App.css";
import { AuthProvider, useAuth } from "@/lib/auth";
import AppShell from "@/components/AppShell";
import Login from "@/pages/Login";
import OidcComplete from "@/pages/OidcComplete";
import WorkspaceSelect from "@/pages/WorkspaceSelect";
import { Loading } from "@/components/Loading";
import { Toaster } from "sonner";

const CfoCockpit = lazy(() => import("@/pages/Cfo"));
const CfoInsightDrilldown = lazy(() => import("@/pages/CfoInsightDrilldown"));
const KpiDrilldown = lazy(() => import("@/pages/KpiDrilldown"));
const AuditCommittee = lazy(() => import("@/pages/AuditCommittee"));
const AiNarrativePage = lazy(() => import("@/pages/AiNarrative"));
const RiskHeatmap = lazy(() => import("@/pages/RiskHeatmap"));
const HeatmapDrilldown = lazy(() => import("@/pages/HeatmapDrilldown"));
const AgentsWorkbench = lazy(() => import("@/pages/AgentsWorkbench"));
const WorkflowAutomation = lazy(() => import("@/pages/WorkflowAutomation"));
const DataMappingHub = lazy(() => import("@/pages/DataMappingHub"));
const OperationsHub = lazy(() => import("@/pages/OperationsHub"));
const DqExceptions = lazy(() => import("@/pages/DqExceptions"));
const CollectionQueues = lazy(() => import("@/pages/CollectionQueues"));
const ReasonReview = lazy(() => import("@/pages/ReasonReview"));
const Promises = lazy(() => import("@/pages/Promises"));
const Comms = lazy(() => import("@/pages/Comms"));
const NbaQueue = lazy(() => import("@/pages/NbaQueue"));
const AgeingTower = lazy(() => import("@/pages/AgeingTower"));
const EntityExposure = lazy(() => import("@/pages/EntityExposure"));
const PartyRegister = lazy(() => import("@/pages/PartyRegister"));
const PartyDetail = lazy(() => import("@/pages/PartyDetail"));
const NetExposure = lazy(() => import("@/pages/NetExposure"));
const SecurityDeposit = lazy(() => import("@/pages/SecurityDeposit"));
const Prepayment = lazy(() => import("@/pages/Prepayment"));
const Provision = lazy(() => import("@/pages/Provision"));
const Forecast = lazy(() => import("@/pages/Forecast"));
const PaymentRecon = lazy(() => import("@/pages/PaymentRecon"));
const InvoiceExtract = lazy(() => import("@/pages/InvoiceExtract"));
const LitigationCases = lazy(() => import("@/pages/LitigationCases"));
const Disputes = lazy(() => import("@/pages/Disputes"));
const Exits = lazy(() => import("@/pages/Exits"));
const ControlLibrary = lazy(() => import("@/pages/ControlLibrary"));
const ControlDetail = lazy(() => import("@/pages/ControlDetail"));
const ControlRunDetail = lazy(() => import("@/pages/ControlRunDetail"));
const ControlRuns = lazy(() => import("@/pages/ControlRuns"));
const FailedControls = lazy(() => import("@/pages/FailedControls"));
const Exceptions = lazy(() => import("@/pages/Exceptions"));
const ExceptionDetail = lazy(() => import("@/pages/ExceptionDetail"));
const RepeatFindings = lazy(() => import("@/pages/RepeatFindings"));
const TasksList = lazy(() => import("@/pages/TasksList"));
const TaskManagementDashboard = lazy(() => import("@/pages/TaskManagementDashboard"));
const TaskDetail = lazy(() => import("@/pages/TaskDetail"));
const SlaTracker = lazy(() => import("@/pages/SlaTracker"));
const EscalationCenter = lazy(() => import("@/pages/EscalationCenter"));
const ApprovalQueue = lazy(() => import("@/pages/ApprovalQueue"));
const DelegateBoard = lazy(() => import("@/pages/DelegateBoard"));
const EvidenceHub = lazy(() => import("@/pages/EvidenceHub"));
const EvidenceRequests = lazy(() => import("@/pages/EvidenceRequests"));
const EvidenceReview = lazy(() => import("@/pages/EvidenceReview"));
const AiEvidence = lazy(() => import("@/pages/AiEvidence"));
const AuditPack = lazy(() => import("@/pages/AuditPack"));
const EntityMaster = lazy(() => import("@/pages/EntityMaster"));
const EntityUnitConfig = lazy(() => import("@/pages/EntityUnitConfig"));
const PartyMaster = lazy(() => import("@/pages/PartyMaster"));
const Hierarchy = lazy(() => import("@/pages/Hierarchy"));
const SlaRules = lazy(() => import("@/pages/SlaRules"));
const EscalationMatrix = lazy(() => import("@/pages/EscalationMatrix"));
const RiskRules = lazy(() => import("@/pages/RiskRules"));
const NotificationSettings = lazy(() => import("@/pages/NotificationSettings"));
const AuditTrail = lazy(() => import("@/pages/AuditTrail"));
const DataIngestion = lazy(() => import("@/pages/DataIngestion"));
const IaScopeIngestion = lazy(() => import("@/pages/IaScopeIngestion"));
const IaScopeDataRequirement = lazy(() => import("@/pages/IaScopeDataRequirement"));
const AtrTracker = lazy(() => import("@/pages/AtrTracker"));
const UniqueObservations = lazy(() => import("@/pages/UniqueObservations"));
const UniqueAnalytics = lazy(() => import("@/pages/UniqueAnalytics"));
const PresentationComposer = lazy(() => import("@/pages/PresentationComposer"));
const AnalyticalDatasets = lazy(() => import("@/pages/AnalyticalDatasets"));
const AuditObservationManagement = lazy(() => import("@/pages/AuditObservationManagement"));
const PriorAudits = lazy(() => import("@/pages/PriorAudits"));
const RiskRatingCalculation = lazy(() => import("@/pages/RiskRatingCalculation"));
const NewAuditReport = lazy(() => import("@/pages/NewAuditReport"));
const NewAuditReportBackground = lazy(() => import("@/pages/NewAuditReportBackground"));
const NewAuditReportRiskRating = lazy(() => import("@/pages/NewAuditReportRiskRating"));
const NewAuditReportDistribution = lazy(() => import("@/pages/NewAuditReportDistribution"));
const NewAuditReportSampling = lazy(() => import("@/pages/NewAuditReportSampling"));
const NewAuditReportKeyMetrics = lazy(() => import("@/pages/NewAuditReportKeyMetrics"));
const NewAuditReportOverallAnalysis = lazy(() => import("@/pages/NewAuditReportOverallAnalysis"));
const NewAuditReportAreaWiseSummary = lazy(() => import("@/pages/NewAuditReportAreaWiseSummary"));
const NewAuditReportProcessImprovement = lazy(() => import("@/pages/NewAuditReportProcessImprovement"));
const NewAuditReportOutstandingCustomer = lazy(() => import("@/pages/NewAuditReportOutstandingCustomer"));
const NewAuditReportVendorAdvances = lazy(() => import("@/pages/NewAuditReportVendorAdvances"));
const NewAuditReportActionTakenSummary = lazy(() => import("@/pages/NewAuditReportActionTakenSummary"));
const NewAuditReportPreview = lazy(() => import("@/pages/NewAuditReportPreview"));
const NewAuditObservation = lazy(() => import("@/pages/NewAuditObservation"));

function Protected({ children }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

function LazyPage({ children }) {
  return <Suspense fallback={<Loading label="Loading page…" />}>{children}</Suspense>;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Toaster position="top-right" richColors />
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/auth/oidc/complete" element={<OidcComplete />} />
          <Route
            path="/workspace"
            element={
              <Protected>
                <WorkspaceSelect />
              </Protected>
            }
          />
          <Route path="/" element={<Navigate to="/workspace" replace />} />
          <Route
            element={
              <Protected>
                <AppShell />
              </Protected>
            }
          >
            <Route path="/workflow" element={<LazyPage><WorkflowAutomation /></LazyPage>} />
            <Route path="/data" element={<LazyPage><DataMappingHub /></LazyPage>} />
            <Route path="/operations" element={<LazyPage><OperationsHub /></LazyPage>} />
            <Route path="/operations/prior-audits" element={<LazyPage><PriorAudits /></LazyPage>} />
            <Route path="/operations/ia-scope" element={<LazyPage><IaScopeIngestion /></LazyPage>} />
            <Route path="/operations/audit-observations" element={<LazyPage><AuditObservationManagement /></LazyPage>} />
            <Route path="/operations/risk-rating" element={<LazyPage><RiskRatingCalculation /></LazyPage>} />
            <Route path="/operations/new-audit-report" element={<LazyPage><NewAuditReport /></LazyPage>} />
            <Route path="/operations/new-audit-report/preview" element={<LazyPage><NewAuditReportPreview /></LazyPage>} />
            <Route path="/operations/new-audit-report/background" element={<LazyPage><NewAuditReportBackground /></LazyPage>} />
            <Route path="/operations/new-audit-report/risk-rating" element={<LazyPage><NewAuditReportRiskRating /></LazyPage>} />
            <Route path="/operations/new-audit-report/distribution" element={<LazyPage><NewAuditReportDistribution /></LazyPage>} />
            <Route path="/operations/new-audit-report/sampling" element={<LazyPage><NewAuditReportSampling /></LazyPage>} />
            <Route path="/operations/new-audit-report/key-metrics" element={<LazyPage><NewAuditReportKeyMetrics /></LazyPage>} />
            <Route path="/operations/new-audit-report/overall-analysis" element={<LazyPage><NewAuditReportOverallAnalysis /></LazyPage>} />
            <Route path="/operations/new-audit-report/area-wise-summary" element={<LazyPage><NewAuditReportAreaWiseSummary /></LazyPage>} />
            <Route path="/operations/new-audit-report/process-improvement" element={<LazyPage><NewAuditReportProcessImprovement /></LazyPage>} />
            <Route path="/operations/new-audit-report/outstanding-customer" element={<LazyPage><NewAuditReportOutstandingCustomer /></LazyPage>} />
            <Route path="/operations/new-audit-report/vendor-advances" element={<LazyPage><NewAuditReportVendorAdvances /></LazyPage>} />
            <Route path="/operations/new-audit-report/action-taken-summary" element={<LazyPage><NewAuditReportActionTakenSummary /></LazyPage>} />
            <Route path="/operations/new-audit-report/observation" element={<LazyPage><NewAuditObservation /></LazyPage>} />
            <Route path="/operations/edit-audit-report" element={<LazyPage><NewAuditReport /></LazyPage>} />
            <Route path="/operations/edit-audit-report/preview" element={<LazyPage><NewAuditReportPreview /></LazyPage>} />
            <Route path="/operations/edit-audit-report/background" element={<LazyPage><NewAuditReportBackground /></LazyPage>} />
            <Route path="/operations/edit-audit-report/risk-rating" element={<LazyPage><NewAuditReportRiskRating /></LazyPage>} />
            <Route path="/operations/edit-audit-report/distribution" element={<LazyPage><NewAuditReportDistribution /></LazyPage>} />
            <Route path="/operations/edit-audit-report/sampling" element={<LazyPage><NewAuditReportSampling /></LazyPage>} />
            <Route path="/operations/edit-audit-report/key-metrics" element={<LazyPage><NewAuditReportKeyMetrics /></LazyPage>} />
            <Route path="/operations/edit-audit-report/overall-analysis" element={<LazyPage><NewAuditReportOverallAnalysis /></LazyPage>} />
            <Route path="/operations/edit-audit-report/area-wise-summary" element={<LazyPage><NewAuditReportAreaWiseSummary /></LazyPage>} />
            <Route path="/operations/edit-audit-report/process-improvement" element={<LazyPage><NewAuditReportProcessImprovement /></LazyPage>} />
            <Route path="/operations/edit-audit-report/outstanding-customer" element={<LazyPage><NewAuditReportOutstandingCustomer /></LazyPage>} />
            <Route path="/operations/edit-audit-report/vendor-advances" element={<LazyPage><NewAuditReportVendorAdvances /></LazyPage>} />
            <Route path="/operations/edit-audit-report/action-taken-summary" element={<LazyPage><NewAuditReportActionTakenSummary /></LazyPage>} />
            <Route path="/operations/edit-audit-report/observation" element={<LazyPage><NewAuditObservation /></LazyPage>} />
            <Route path="/operations/new-observation" element={<Navigate to="/operations/new-audit-report/observation" replace />} />
            <Route path="/reporting/ia-scope-data-requirement" element={<LazyPage><IaScopeDataRequirement /></LazyPage>} />
            <Route path="/reporting/atr" element={<LazyPage><AtrTracker /></LazyPage>} />
            <Route path="/reporting/unique-observations" element={<LazyPage><UniqueObservations /></LazyPage>} />
            <Route path="/reporting/unique-analytics" element={<LazyPage><UniqueAnalytics /></LazyPage>} />
            <Route path="/reporting/presentations" element={<LazyPage><PresentationComposer /></LazyPage>} />
            <Route path="/reporting/datasets" element={<LazyPage><AnalyticalDatasets /></LazyPage>} />
            <Route path="/cfo" element={<LazyPage><CfoCockpit /></LazyPage>} />
            <Route path="/cfo/insights/:section/:key" element={<LazyPage><CfoInsightDrilldown /></LazyPage>} />
            <Route path="/kpi/:kpiKey" element={<LazyPage><KpiDrilldown /></LazyPage>} />
            <Route path="/audit-committee" element={<LazyPage><AuditCommittee /></LazyPage>} />
            <Route path="/ai-narrative" element={<LazyPage><AiNarrativePage /></LazyPage>} />
            <Route path="/agents" element={<LazyPage><AgentsWorkbench /></LazyPage>} />
            <Route path="/dq/exceptions" element={<LazyPage><DqExceptions /></LazyPage>} />
            <Route path="/collections/queues" element={<LazyPage><CollectionQueues /></LazyPage>} />
            <Route path="/collections/promises" element={<LazyPage><Promises /></LazyPage>} />
            <Route path="/collections/comms" element={<LazyPage><Comms /></LazyPage>} />
            <Route path="/collections/nba" element={<LazyPage><NbaQueue /></LazyPage>} />
            <Route path="/reasons" element={<LazyPage><ReasonReview /></LazyPage>} />
            <Route path="/risk-heatmap/drill" element={<LazyPage><HeatmapDrilldown /></LazyPage>} />
            <Route path="/risk-heatmap" element={<LazyPage><RiskHeatmap /></LazyPage>} />
            <Route path="/ageing" element={<LazyPage><AgeingTower /></LazyPage>} />
            <Route path="/entities" element={<LazyPage><EntityExposure /></LazyPage>} />
            <Route path="/parties" element={<LazyPage><PartyRegister /></LazyPage>} />
            <Route path="/parties/:pid" element={<LazyPage><PartyDetail /></LazyPage>} />
            <Route path="/net-exposure" element={<LazyPage><NetExposure /></LazyPage>} />
            <Route path="/security-deposit" element={<LazyPage><SecurityDeposit /></LazyPage>} />
            <Route path="/prepayment" element={<LazyPage><Prepayment /></LazyPage>} />
            <Route path="/provision" element={<LazyPage><Provision /></LazyPage>} />
            <Route path="/forecast" element={<LazyPage><Forecast /></LazyPage>} />
            <Route path="/recon" element={<LazyPage><PaymentRecon /></LazyPage>} />
            <Route path="/invoices" element={<LazyPage><InvoiceExtract /></LazyPage>} />
            <Route path="/litigation/cases" element={<LazyPage><LitigationCases /></LazyPage>} />
            <Route path="/litigation" element={<Navigate to="/litigation/cases" replace />} />
            <Route path="/fnf" element={<Navigate to="/exits" replace />} />
            <Route path="/disputes" element={<LazyPage><Disputes /></LazyPage>} />
            <Route path="/exits" element={<LazyPage><Exits /></LazyPage>} />
            <Route path="/controls/library" element={<LazyPage><ControlLibrary /></LazyPage>} />
            <Route path="/controls/library/:cid" element={<LazyPage><ControlDetail /></LazyPage>} />
            <Route path="/controls/runs" element={<LazyPage><ControlRuns /></LazyPage>} />
            <Route path="/controls/runs/:rid" element={<LazyPage><ControlRunDetail /></LazyPage>} />
            <Route path="/controls/failed" element={<LazyPage><FailedControls /></LazyPage>} />
            <Route path="/exceptions" element={<LazyPage><Exceptions /></LazyPage>} />
            <Route path="/exceptions/:eid" element={<LazyPage><ExceptionDetail /></LazyPage>} />
            <Route path="/repeat-findings" element={<LazyPage><RepeatFindings /></LazyPage>} />
            <Route path="/tasks/dashboard" element={<LazyPage><TaskManagementDashboard /></LazyPage>} />
            <Route path="/tasks/my" element={<LazyPage><TasksList scope="my" /></LazyPage>} />
            <Route path="/tasks/assigned-by-me" element={<LazyPage><TasksList scope="assigned-by-me" /></LazyPage>} />
            <Route path="/tasks/department" element={<LazyPage><TasksList scope="department" /></LazyPage>} />
            <Route path="/tasks/team" element={<LazyPage><TasksList scope="team" /></LazyPage>} />
            <Route path="/tasks/delegate-board" element={<LazyPage><DelegateBoard /></LazyPage>} />
            <Route path="/tasks/overdue" element={<LazyPage><TasksList scope="overdue" /></LazyPage>} />
            <Route path="/tasks/closed" element={<LazyPage><TasksList scope="closed" /></LazyPage>} />
            <Route path="/tasks" element={<LazyPage><TasksList scope="all" /></LazyPage>} />
            <Route path="/tasks/:tid" element={<LazyPage><TaskDetail /></LazyPage>} />
            <Route path="/sla" element={<LazyPage><SlaTracker /></LazyPage>} />
            <Route path="/escalation" element={<LazyPage><EscalationCenter /></LazyPage>} />
            <Route path="/approvals" element={<LazyPage><ApprovalQueue /></LazyPage>} />
            <Route path="/evidence" element={<LazyPage><EvidenceHub /></LazyPage>} />
            <Route path="/evidence/requests" element={<LazyPage><EvidenceRequests /></LazyPage>} />
            <Route path="/evidence/review" element={<LazyPage><EvidenceReview /></LazyPage>} />
            <Route path="/evidence/ai" element={<LazyPage><AiEvidence /></LazyPage>} />
            <Route path="/evidence/pack" element={<LazyPage><AuditPack /></LazyPage>} />
            <Route path="/config/entities" element={<LazyPage><EntityMaster /></LazyPage>} />
            <Route path="/config/entity-unit-map" element={<LazyPage><EntityUnitConfig /></LazyPage>} />
            <Route path="/config/data-ingestion" element={<LazyPage><DataIngestion /></LazyPage>} />
            <Route path="/config/parties" element={<LazyPage><PartyMaster /></LazyPage>} />
            <Route path="/config/hierarchy" element={<LazyPage><Hierarchy /></LazyPage>} />
            <Route path="/config/sla-rules" element={<LazyPage><SlaRules /></LazyPage>} />
            <Route path="/config/escalation-matrix" element={<LazyPage><EscalationMatrix /></LazyPage>} />
            <Route path="/config/risk-rules" element={<LazyPage><RiskRules /></LazyPage>} />
            <Route path="/config/notifications" element={<LazyPage><NotificationSettings /></LazyPage>} />
            <Route path="/audit-trail" element={<LazyPage><AuditTrail /></LazyPage>} />
          </Route>
          <Route path="*" element={<Navigate to="/workspace" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
