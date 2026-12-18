import { useState, useEffect } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import { Textarea } from "@/components/common/Textarea";
import { toast } from "sonner";
import { updateProject } from "@/lib/api";
import { Building2, Calendar, Coins, AlertCircle } from "lucide-react";

const PROJECT_TYPE_OPTIONS = [
  { value: "residential", label: "Residential" },
  { value: "apartment", label: "Apartment" },
  { value: "villa", label: "Villa" },
  { value: "commercial", label: "Commercial" },
  { value: "office", label: "Office" },
];

const PROJECT_STATUS_OPTIONS = [
  { value: "planning", label: "Planning" },
  { value: "in_progress", label: "In Progress" },
  { value: "on_hold", label: "On Hold" },
  { value: "completed", label: "Completed" },
  { value: "cancelled", label: "Cancelled" },
];

const SERVICE_OPTIONS = [
  { id: "construction", name: "Construction" },
  { id: "interior_design", name: "Interior Design & Execution" },
  { id: "turnkey", name: "Turnkey Project" },
  { id: "architecture", name: "Architecture Design" },
  { id: "renovation", name: "Renovation & Remodeling" },
  { id: "structural", name: "Structural Design" },
  { id: "consultation", name: "Project Consultation" },
];

export function EditProjectDialog({ project, open, onOpenChange, onProjectUpdated }) {
  const [name, setName] = useState("");
  const [type, setType] = useState("residential");
  const [status, setStatus] = useState("planning");
  const [location, setLocation] = useState("");
  const [city, setCity] = useState("");
  const [expectedDate, setExpectedDate] = useState("");
  const [expectedTotalBudget, setExpectedTotalBudget] = useState("");
  const [progress, setProgress] = useState("");
  const [description, setDescription] = useState("");
  const [serviceTypes, setServiceTypes] = useState([]);

  const [saving, setSaving] = useState(false);
  const [apiError, setApiError] = useState("");
  const [fieldErrors, setFieldErrors] = useState({});

  useEffect(() => {
    if (project && open) {
      setName(project.name || "");
      setType(project.type || project.projectType || "residential");
      setStatus(project.status || "planning");
      setLocation(project.location || "");
      setCity(project.city || "");
      setExpectedDate(project.expectedDate || project.expectedCompletion || "");
      setExpectedTotalBudget(
        project.expectedTotalBudget != null
          ? String(project.expectedTotalBudget)
          : project.budget != null
            ? String(project.budget)
            : ""
      );
      setProgress(project.progress != null ? String(project.progress) : "");
      setDescription(project.description || "");
      setServiceTypes(Array.isArray(project.serviceTypes) ? [...project.serviceTypes] : []);
      setApiError("");
      setFieldErrors({});
    }
  }, [project, open]);

  const toggleService = (id) => {
    setServiceTypes((prev) =>
      prev.includes(id) ? prev.filter((s) => s !== id) : [...prev, id]
    );
  };

  const validateForm = () => {
    const errors = {};
    if (!name.trim()) {
      errors.name = "Project name is required.";
    }

    if (expectedTotalBudget !== "") {
      const num = Number(expectedTotalBudget);
      if (isNaN(num)) {
        errors.expectedTotalBudget = "Expected total budget must be a valid number.";
      } else if (num < 0) {
        errors.expectedTotalBudget = "Expected total budget cannot be negative.";
      }
    }

    if (progress !== "") {
      const p = Number(progress);
      if (isNaN(p) || p < 0 || p > 100) {
        errors.progress = "Progress must be a percentage between 0 and 100.";
      }
    }

    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e) => {
    if (e) e.preventDefault();
    if (!project?.id) return;

    if (!validateForm()) {
      return;
    }

    setSaving(true);
    setApiError("");

    try {
      const payload = {
        name: name.trim(),
        type,
        status,
        location: location.trim(),
        city: city.trim(),
        description: description.trim(),
        serviceTypes,
        expectedDate: expectedDate || null,
        expectedCompletion: expectedDate || null,
        expectedTotalBudget: expectedTotalBudget !== "" ? Number(expectedTotalBudget) : null,
        budget: expectedTotalBudget !== "" ? Number(expectedTotalBudget) : null,
        progress_percent: progress !== "" ? Number(progress) : undefined,
      };

      const result = await updateProject(project.id, payload);
      toast.success("Project updated successfully");
      if (onProjectUpdated) {
        onProjectUpdated(result?.data || result);
      }
      onOpenChange(false);
    } catch (err) {
      console.error("Failed to update project", err);
      const errors = err?.errors || {};
      const msg =
        errors?.non_field_errors?.[0] ||
        errors?.name?.[0] ||
        errors?.expectedTotalBudget?.[0] ||
        errors?.budget?.[0] ||
        errors?.expectedDate?.[0] ||
        err?.message ||
        "Failed to update project. Please check the values entered.";
      setApiError(msg);
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="text-xl font-bold flex items-center gap-2">
            <Building2 className="w-5 h-5 text-primary" />
            Edit Project
          </DialogTitle>
        </DialogHeader>

        {apiError && (
          <div
            className="p-3 rounded-md bg-destructive/15 text-destructive text-sm flex items-start gap-2"
            data-testid="edit-project-error-banner"
          >
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            <span>{apiError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4 py-2">
          {/* Project Name */}
          <div>
            <Label htmlFor="edit-project-name" className="text-sm font-medium">
              Project Name <span className="text-destructive">*</span>
            </Label>
            <Input
              id="edit-project-name"
              type="text"
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                if (fieldErrors.name) setFieldErrors((prev) => ({ ...prev, name: undefined }));
              }}
              placeholder="e.g. Skyline Villa"
              data-testid="edit-project-name-input"
              className="mt-1"
            />
            {fieldErrors.name && (
              <span className="text-xs text-destructive mt-1 block">{fieldErrors.name}</span>
            )}
          </div>

          {/* Type and Status */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <Label htmlFor="edit-project-type" className="text-sm font-medium">
                Project Type <span className="text-destructive">*</span>
              </Label>
              <Select
                id="edit-project-type"
                value={type}
                onChange={(e) => setType(e.target.value)}
                data-testid="edit-project-type-select"
                className="mt-1 w-full"
              >
                {PROJECT_TYPE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <Label htmlFor="edit-project-status" className="text-sm font-medium">
                Status
              </Label>
              <Select
                id="edit-project-status"
                value={status}
                onChange={(e) => setStatus(e.target.value)}
                data-testid="edit-project-status-select"
                className="mt-1 w-full"
              >
                {PROJECT_STATUS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          {/* Location and City */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <Label htmlFor="edit-project-location" className="text-sm font-medium">
                Site Address / Location
              </Label>
              <Input
                id="edit-project-location"
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="e.g. Jubilee Hills Road 36"
                data-testid="edit-project-location-input"
                className="mt-1"
              />
            </div>

            <div>
              <Label htmlFor="edit-project-city" className="text-sm font-medium">
                City
              </Label>
              <Input
                id="edit-project-city"
                type="text"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="e.g. Hyderabad"
                data-testid="edit-project-city-input"
                className="mt-1"
              />
            </div>
          </div>

          {/* Expected Date (Optional) and Expected Total Budget (Optional) */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <Label htmlFor="edit-project-expected-date" className="text-sm font-medium flex items-center gap-1">
                <Calendar className="w-3.5 h-3.5 text-muted-foreground" />
                Expected Date <span className="text-muted-foreground text-xs">(Optional)</span>
              </Label>
              <Input
                id="edit-project-expected-date"
                type="date"
                value={expectedDate}
                onChange={(e) => setExpectedDate(e.target.value)}
                data-testid="edit-project-expected-date-input"
                className="mt-1"
              />
            </div>

            <div>
              <Label htmlFor="edit-project-expected-budget" className="text-sm font-medium flex items-center gap-1">
                <Coins className="w-3.5 h-3.5 text-muted-foreground" />
                Expected Total Budget <span className="text-muted-foreground text-xs">(Optional)</span>
              </Label>
              <Input
                id="edit-project-expected-budget"
                type="number"
                min="0"
                step="any"
                value={expectedTotalBudget}
                onChange={(e) => {
                  setExpectedTotalBudget(e.target.value);
                  if (fieldErrors.expectedTotalBudget) {
                    setFieldErrors((prev) => ({ ...prev, expectedTotalBudget: undefined }));
                  }
                }}
                placeholder="e.g. 8500000"
                data-testid="edit-project-expected-budget-input"
                className="mt-1"
              />
              {fieldErrors.expectedTotalBudget && (
                <span className="text-xs text-destructive mt-1 block">
                  {fieldErrors.expectedTotalBudget}
                </span>
              )}
            </div>
          </div>

          {/* Progress Percent */}
          <div>
            <Label htmlFor="edit-project-progress" className="text-sm font-medium">
              Progress (%) <span className="text-muted-foreground text-xs">(0 - 100)</span>
            </Label>
            <Input
              id="edit-project-progress"
              type="number"
              min="0"
              max="100"
              value={progress}
              onChange={(e) => {
                setProgress(e.target.value);
                if (fieldErrors.progress) {
                  setFieldErrors((prev) => ({ ...prev, progress: undefined }));
                }
              }}
              placeholder="e.g. 25"
              data-testid="edit-project-progress-input"
              className="mt-1"
            />
            {fieldErrors.progress && (
              <span className="text-xs text-destructive mt-1 block">{fieldErrors.progress}</span>
            )}
          </div>

          {/* Description */}
          <div>
            <Label htmlFor="edit-project-description" className="text-sm font-medium">
              Description <span className="text-muted-foreground text-xs">(Optional)</span>
            </Label>
            <Textarea
              id="edit-project-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Detailed description of the project..."
              rows={3}
              data-testid="edit-project-description-textarea"
              className="mt-1"
            />
          </div>

          {/* Service Types */}
          <div>
            <Label className="text-sm font-medium block mb-2">Project Services</Label>
            <div className="flex flex-wrap gap-2">
              {SERVICE_OPTIONS.map((srv) => {
                const isSelected = serviceTypes.includes(srv.id);
                return (
                  <button
                    key={srv.id}
                    type="button"
                    onClick={() => toggleService(srv.id)}
                    className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${
                      isSelected
                        ? "bg-primary text-primary-foreground border-primary"
                        : "bg-background text-foreground border-border hover:bg-muted"
                    }`}
                  >
                    {srv.name}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="pt-4 flex justify-end gap-2 border-t">
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={saving}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={saving}
              data-testid="edit-project-submit-btn"
            >
              {saving ? "Saving Changes..." : "Save Changes"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

