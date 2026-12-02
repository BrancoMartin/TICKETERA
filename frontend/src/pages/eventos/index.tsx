import type { GetServerSideProps } from "next";

/** The event list lives on the home page. */
export const getServerSideProps: GetServerSideProps = async () => ({
  redirect: { destination: "/#eventos", permanent: false },
});

export default function EventsRedirect() {
  return null;
}
