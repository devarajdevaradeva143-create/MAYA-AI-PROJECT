interface Props {
  active: string;
  onSelect: (level: string) => void;
}

const LEVELS: { id: string; label: string }[] = [
  { id: "space", label: "SPACE" },
  { id: "globe", label: "GLOBE" },
  { id: "continent", label: "CONTINENT" },
  { id: "country", label: "COUNTRY" },
  { id: "state", label: "STATE" },
  { id: "city", label: "CITY" },
  { id: "local", label: "LOCAL" },
  { id: "street", label: "STREET" },
];

export function ZoomRail({ active, onSelect }: Props) {
  return (
    <div className="panel zoom-rail">
      {LEVELS.map((level) => (
        <button
          key={level.id}
          className={`ctrl-btn${active === level.id ? " active" : ""}`}
          onClick={() => onSelect(level.id)}
        >
          {level.label}
        </button>
      ))}
    </div>
  );
}
