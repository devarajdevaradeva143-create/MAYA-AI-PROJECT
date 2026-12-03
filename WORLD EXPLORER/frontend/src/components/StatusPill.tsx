interface Props {
  online: boolean;
  label: string;
}

export function StatusPill({ online, label }: Props) {
  return (
    <div className="panel status-pill">
      <span className={`dot${online ? " online" : ""}`} />
      {label}
    </div>
  );
}
